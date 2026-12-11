"""link local authorization records to Clerk identities

Revision ID: 0016
Revises: 0015
"""
from alembic import op
import sqlalchemy as sa

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("users"):
        raise RuntimeError("Cannot migrate Clerk authentication: users table does not exist")

    columns = {column["name"]: column for column in inspector.get_columns("users")}
    if "clerk_user_id" not in columns:
        op.add_column("users", sa.Column("clerk_user_id", sa.String(length=64), nullable=True))
        columns = {column["name"]: column for column in sa.inspect(bind).get_columns("users")}

    column = columns["clerk_user_id"]
    if not isinstance(column["type"], sa.String) or column["type"].length != 64 or not column["nullable"]:
        raise RuntimeError(
            "Cannot migrate Clerk authentication: users.clerk_user_id must be nullable VARCHAR(64)"
        )

    indexes = sa.inspect(bind).get_indexes("users")
    named_index = next((index for index in indexes if index["name"] == "ix_users_clerk_user_id"), None)
    if named_index and (
        named_index.get("column_names") != ["clerk_user_id"] or not named_index.get("unique")
    ):
        raise RuntimeError(
            "Cannot migrate Clerk authentication: ix_users_clerk_user_id has an incompatible definition"
        )

    if named_index:
        return

    equivalent_unique_index = any(
        index.get("column_names") == ["clerk_user_id"] and index.get("unique")
        for index in indexes
    )
    equivalent_unique_constraint = any(
        constraint.get("column_names") == ["clerk_user_id"]
        for constraint in sa.inspect(bind).get_unique_constraints("users")
    )
    if not equivalent_unique_index and not equivalent_unique_constraint:
        op.create_index("ix_users_clerk_user_id", "users", ["clerk_user_id"], unique=True)


def downgrade():
    with op.batch_alter_table("users") as batch:
        batch.drop_index("ix_users_clerk_user_id")
        batch.drop_column("clerk_user_id")
