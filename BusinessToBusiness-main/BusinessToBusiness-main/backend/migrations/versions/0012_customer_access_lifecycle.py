"""Scoped customer onboarding and session revocation; preserve existing grants.
Revision ID: 0012
Revises: 0011
"""
from alembic import op
import sqlalchemy as sa
revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def add_column(table, column):
    # Revision 0001 builds current metadata on clean installations.
    if column.name not in {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}:
        op.add_column(table, column)


def upgrade():
    bind = op.get_bind()
    duplicates = bind.execute(sa.text("SELECT lower(trim(email)) FROM users GROUP BY lower(trim(email)) HAVING count(*) > 1")).fetchall()
    if duplicates:
        raise RuntimeError("Normalized email collisions exist. Resolve account ownership before migration; no accounts have been merged.")
    add_column("users", sa.Column("auth_version", sa.Integer(), nullable=False, server_default="0"))
    add_column("users", sa.Column("temporary_password_expires_at", sa.DateTime(timezone=True), nullable=True))
    add_column("project_users", sa.Column("workspace_scope", sa.JSON(), nullable=True))
    add_column("rooms", sa.Column("selections_initialized", sa.JSON(), nullable=False, server_default="[]"))
    existing = {c["name"]: c for c in sa.inspect(bind).get_columns("customer_invitations")}
    with op.batch_alter_table("customer_invitations") as batch:
        if not existing["inquiry_id"]["nullable"]: batch.alter_column("inquiry_id", existing_type=sa.String(36), nullable=True)
        if "email_dispatch_state" not in existing: batch.add_column(sa.Column("email_dispatch_state", sa.String(32), nullable=False, server_default="NOT_SENT"))
        if "onboarding_method" not in existing: batch.add_column(sa.Column("onboarding_method", sa.String(32), nullable=False, server_default="SETUP_LINK"))
    bind.execute(sa.text("UPDATE users SET email = lower(trim(email))"))
    bind.execute(sa.text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_normalized_email ON users (lower(trim(email)))"))
    # Undated legacy temporary passwords must not remain usable indefinitely.
    bind.execute(sa.text("UPDATE users SET temporary_password_expires_at = CURRENT_TIMESTAMP WHERE must_change_password = true"))


def downgrade():
    bind = op.get_bind()
    if bind.execute(sa.text("SELECT count(*) FROM customer_invitations WHERE inquiry_id IS NULL")).scalar():
        raise RuntimeError("Project Access invitations exist; restore the backup for rollback instead of discarding them.")
    op.drop_index("uq_users_normalized_email", table_name="users")
    with op.batch_alter_table("customer_invitations") as batch:
        batch.drop_column("onboarding_method")
        batch.drop_column("email_dispatch_state")
        batch.alter_column("inquiry_id", existing_type=sa.String(36), nullable=False)
    op.drop_column("project_users", "workspace_scope")
    op.drop_column("rooms", "selections_initialized")
    op.drop_column("users", "temporary_password_expires_at")
    op.drop_column("users", "auth_version")
