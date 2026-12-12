"""Create isolated Purchase Order module tables."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "purchase_order_20261204"
down_revision: Union[str, Sequence[str], None] = "pingo_20261203"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

snapshot_json = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "purchase_order_suppliers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=False),
        sa.Column("contact_person", sa.String(length=255), nullable=False),
        sa.Column("gstin", sa.String(length=32), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("city", sa.String(length=120), nullable=False),
        sa.Column("state", sa.String(length=120), nullable=False),
        sa.Column("postal_code", sa.String(length=24), nullable=False),
        sa.Column("country", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("phone", sa.String(length=40), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_purchase_order_suppliers_created_by",
        "purchase_order_suppliers",
        ["created_by"],
    )
    op.create_index(
        "ix_purchase_order_suppliers_active_name",
        "purchase_order_suppliers",
        ["is_active", "company_name"],
    )

    op.create_table(
        "purchase_order_company_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("payload", snapshot_json, nullable=False),
        sa.Column("updated_by", sa.String(length=255), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "purchase_order_assets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("purpose", sa.String(length=24), nullable=False),
        sa.Column("content_type", sa.String(length=80), nullable=False),
        sa.Column("filename", sa.String(length=120), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("uploaded_by", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "purchase_orders",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("purchase_order_number", sa.String(length=120), nullable=False),
        sa.Column("purchase_order_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("subject", sa.String(length=500), nullable=False),
        sa.Column("supplier_name", sa.String(length=255), nullable=False),
        sa.Column("supplier_id", sa.Integer(), nullable=True),
        sa.Column("created_by", sa.String(length=255), nullable=False),
        sa.Column("created_by_name", sa.String(length=255), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("document_snapshot", snapshot_json, nullable=False),
        sa.Column("company_snapshot", snapshot_json, nullable=False),
        sa.Column("supplier_snapshot", snapshot_json, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["purchase_order_suppliers.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("purchase_order_number"),
    )
    op.create_index("ix_purchase_orders_status", "purchase_orders", ["status"])
    op.create_index("ix_purchase_orders_created_by", "purchase_orders", ["created_by"])
    op.create_index(
        "ix_purchase_orders_status_updated",
        "purchase_orders",
        ["status", "updated_at"],
    )
    op.create_index(
        "ix_purchase_orders_creator_updated",
        "purchase_orders",
        ["created_by", "updated_at"],
    )

    op.create_table(
        "purchase_order_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("purchase_order_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("unit", sa.String(length=40), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=16, scale=3), nullable=False),
        sa.Column("unit_rate", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column(
            "calculated_amount",
            sa.Numeric(precision=18, scale=2),
            nullable=False,
        ),
        sa.Column(
            "manual_amount_override",
            sa.Numeric(precision=18, scale=2),
            nullable=True,
        ),
        sa.Column("effective_amount", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_purchase_order_items_order_position",
        "purchase_order_items",
        ["purchase_order_id", "position"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_purchase_order_items_order_position",
        table_name="purchase_order_items",
    )
    op.drop_table("purchase_order_items")
    op.drop_index(
        "ix_purchase_orders_creator_updated",
        table_name="purchase_orders",
    )
    op.drop_index(
        "ix_purchase_orders_status_updated",
        table_name="purchase_orders",
    )
    op.drop_index("ix_purchase_orders_created_by", table_name="purchase_orders")
    op.drop_index("ix_purchase_orders_status", table_name="purchase_orders")
    op.drop_table("purchase_orders")
    op.drop_index(
        "ix_purchase_order_suppliers_active_name",
        table_name="purchase_order_suppliers",
    )
    op.drop_index(
        "ix_purchase_order_suppliers_created_by",
        table_name="purchase_order_suppliers",
    )
    op.drop_table("purchase_order_assets")
    op.drop_table("purchase_order_company_settings")
    op.drop_table("purchase_order_suppliers")
