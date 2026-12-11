"""Customer ownership and administrator isolation hardening.

Revision ID: 0014
Revises: 0013
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = inspect(bind)
    columns = {c["name"] for c in inspector.get_columns("customers")}
    if "created_by_id" not in columns:
        op.add_column("customers", sa.Column("created_by_id", sa.String(length=36), nullable=True))
    indexes = {i.get("name") for i in inspect(bind).get_indexes("customers")}
    if "ix_customers_created_by_id" not in indexes:
        op.create_index("ix_customers_created_by_id", "customers", ["created_by_id"], unique=False)
    if bind.dialect.name != "sqlite":
        fks = {tuple(fk.get("constrained_columns") or []) for fk in inspect(bind).get_foreign_keys("customers")}
        if ("created_by_id",) not in fks:
            op.create_foreign_key(
                "fk_customers_created_by_id_users", "customers", "users",
                ["created_by_id"], ["id"], ondelete="SET NULL",
            )
    # Backfill from a deterministic project owner for existing rows. SQLite and
    # PostgreSQL both support the correlated subquery form below.
    bind.execute(sa.text("""
        UPDATE customers
        SET created_by_id = (
            SELECT MIN(projects.owner_id)
            FROM projects
            WHERE projects.customer_id = customers.id
              AND projects.owner_id IS NOT NULL
        )
        WHERE created_by_id IS NULL
    """))


def downgrade():
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        op.drop_constraint("fk_customers_created_by_id_users", "customers", type_="foreignkey")
    op.drop_index("ix_customers_created_by_id", table_name="customers")
    op.drop_column("customers", "created_by_id")
