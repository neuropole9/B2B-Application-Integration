"""admin ownership RBAC and account invitations

Revision ID: 0013_admin_rbac
Revises: 0012_customer_access_lifecycle
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    # Never infer a global administrator from arbitrary account creation order.
    from app.config import settings
    has_super = bind.execute(sa.text("SELECT COUNT(*) FROM users WHERE role='SUPER_ADMIN'")).scalar() or 0
    promote_id = None
    if not has_super:
        admins = bind.execute(sa.text("SELECT id FROM users WHERE role='ADMIN'")).scalars().all()
        if settings.bootstrap_admin_email:
            promote_id = bind.execute(sa.text("SELECT id FROM users WHERE role='ADMIN' AND lower(trim(email))=:email"),
                {"email": settings.bootstrap_admin_email.strip().lower()}).scalar()
        elif len(admins) == 1:
            promote_id = admins[0]
        if admins and not promote_id:
            raise RuntimeError("Set BOOTSTRAP_ADMIN_EMAIL to the existing administrator authorized to become SUPER_ADMIN before upgrading")
    inspector = inspect(bind)
    user_columns = {column["name"] for column in inspector.get_columns("users")}
    if "created_by_id" not in user_columns:
        op.add_column("users", sa.Column("created_by_id", sa.String(36), nullable=True))
    user_indexes = {index.get("name") for index in inspect(bind).get_indexes("users")}
    if "ix_users_created_by_id" not in user_indexes:
        op.create_index("ix_users_created_by_id", "users", ["created_by_id"], unique=False)
    if bind.dialect.name != "sqlite":
        user_fks = {tuple(fk.get("constrained_columns") or []) for fk in inspect(bind).get_foreign_keys("users")}
        if ("created_by_id",) not in user_fks:
            op.create_foreign_key("fk_users_created_by", "users", "users", ["created_by_id"], ["id"], ondelete="SET NULL")

    if promote_id:
        bind.execute(sa.text("UPDATE users SET role='SUPER_ADMIN' WHERE id=:id"), {"id": promote_id})

    bind.execute(sa.text("""
        UPDATE users SET created_by_id = (
            SELECT pu.created_by FROM project_users pu
            WHERE pu.user_id = users.id AND pu.created_by IS NOT NULL
            ORDER BY pu.created_at ASC LIMIT 1
        )
        WHERE created_by_id IS NULL AND role='USER'
    """))

    if "account_invitations" not in inspect(bind).get_table_names():
        op.create_table(
            "account_invitations",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("normalized_email", sa.String(255), nullable=False),
            sa.Column("token_hash", sa.String(64), nullable=False),
            sa.Column("role", sa.String(32), nullable=False),
            sa.Column("status", sa.String(32), nullable=False, server_default="PENDING"),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("email_dispatch_state", sa.String(32), nullable=False, server_default="NOT_SENT"),
            sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    invitation_indexes = {index.get("name") for index in inspect(bind).get_indexes("account_invitations")}
    for name, cols, unique in (
        ("ix_account_invitations_email_status", ["normalized_email", "status"], False),
        ("ix_account_invitations_token_hash", ["token_hash"], True),
        ("ix_account_invitations_user_id", ["user_id"], False),
        ("ix_account_invitations_created_by", ["created_by"], False),
    ):
        if name not in invitation_indexes:
            op.create_index(name, "account_invitations", cols, unique=unique)


def downgrade():
    op.drop_table("account_invitations")
    bind = op.get_bind()
    op.drop_index("ix_users_created_by_id", table_name="users")
    if bind.dialect.name != "sqlite":
        op.drop_constraint("fk_users_created_by", "users", type_="foreignkey")
    op.drop_column("users", "created_by_id")
