"""Create the missing General Quotation saved records table."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "general_quotation_20261205"
down_revision: Union[str, Sequence[str], None] = "purchase_order_20261204"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "general_saved_quotations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("quote_number", sa.String(length=150), nullable=True),
        sa.Column("customer_name", sa.String(length=255), nullable=True),
        sa.Column("customer_company", sa.String(length=255), nullable=True),
        sa.Column("project_name", sa.String(length=255), nullable=True),
        sa.Column("quote_date", sa.String(length=50), nullable=True),
        sa.Column("owner_user_id", sa.String(length=255), nullable=True),
        sa.Column("created_by_name", sa.String(length=255), nullable=True),
        sa.Column("created_by_email", sa.String(length=320), nullable=True),
        sa.Column("quotation_data", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_general_saved_quotations_status",
        "general_saved_quotations",
        ["status"],
    )
    op.create_index(
        "ix_general_saved_quotations_quote_number",
        "general_saved_quotations",
        ["quote_number"],
    )
    op.create_index(
        "ix_general_saved_quotations_customer_name",
        "general_saved_quotations",
        ["customer_name"],
    )
    op.create_index(
        "ix_general_saved_quotations_project_name",
        "general_saved_quotations",
        ["project_name"],
    )
    op.create_index(
        "ix_general_saved_quotations_owner_user_id",
        "general_saved_quotations",
        ["owner_user_id"],
    )
    op.create_index(
        "ix_general_saved_quotations_owner_updated",
        "general_saved_quotations",
        ["owner_user_id", "updated_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_general_saved_quotations_owner_updated",
        table_name="general_saved_quotations",
    )
    op.drop_index(
        "ix_general_saved_quotations_owner_user_id",
        table_name="general_saved_quotations",
    )
    op.drop_index(
        "ix_general_saved_quotations_project_name",
        table_name="general_saved_quotations",
    )
    op.drop_index(
        "ix_general_saved_quotations_customer_name",
        table_name="general_saved_quotations",
    )
    op.drop_index(
        "ix_general_saved_quotations_quote_number",
        table_name="general_saved_quotations",
    )
    op.drop_index(
        "ix_general_saved_quotations_status",
        table_name="general_saved_quotations",
    )
    op.drop_table("general_saved_quotations")
