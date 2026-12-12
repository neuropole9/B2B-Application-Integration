"""Create integrated Invoice tables.

Revision ID: invoice_20261202
Revises: 65b397609f5f
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "invoice_20261202"
down_revision: Union[str, Sequence[str], None] = "65b397609f5f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("phone", sa.String(30), nullable=False),
        sa.Column("email", sa.String(120), nullable=False),
        sa.Column("gstin", sa.String(30), nullable=True),
        sa.Column("state", sa.String(100), nullable=False),
        sa.Column("state_code", sa.String(10), nullable=False),
        sa.Column("pan", sa.String(20), nullable=True),
        sa.Column("bank_name", sa.String(100), nullable=True),
        sa.Column("account_holder", sa.String(200), nullable=True),
        sa.Column("account_number", sa.String(40), nullable=True),
        sa.Column("ifsc", sa.String(20), nullable=True),
        sa.Column("branch", sa.String(100), nullable=True),
        sa.Column("owner_clerk_id", sa.String(255), nullable=True),
    )
    op.create_index(
        "ix_companies_owner_clerk_id",
        "companies",
        ["owner_clerk_id"],
    )

    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("billing_address", sa.Text(), nullable=False),
        sa.Column("phone", sa.String(30), nullable=False),
        sa.Column("email", sa.String(120), nullable=False),
        sa.Column("gstin", sa.String(30), nullable=True),
        sa.Column("state", sa.String(100), nullable=False),
        sa.Column("state_code", sa.String(10), nullable=False),
        sa.Column("owner_clerk_id", sa.String(255), nullable=True),
    )
    op.create_index(
        "ix_customers_owner_clerk_id",
        "customers",
        ["owner_clerk_id"],
    )

    op.create_table(
        "products",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("sku", sa.String(100), nullable=True),
        sa.Column("hsn_sac", sa.String(30), nullable=False),
        sa.Column("unit", sa.String(30), nullable=False),
        sa.Column("price", sa.Numeric(12, 2), nullable=False),
        sa.Column("gst_rate", sa.Numeric(5, 2), nullable=False),
        sa.Column("stock_quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("owner_clerk_id", sa.String(255), nullable=True),
        sa.UniqueConstraint("sku"),
    )
    op.create_index("ix_products_name", "products", ["name"])
    op.create_index(
        "ix_products_owner_clerk_id",
        "products",
        ["owner_clerk_id"],
    )

    op.create_table(
        "invoices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("invoice_number", sa.String(50), nullable=False, unique=True),
        sa.Column("invoice_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("place_of_supply", sa.String(100), nullable=False),
        sa.Column("place_state_code", sa.String(10), nullable=False),
        sa.Column("payment_terms", sa.String(200), nullable=False),
        sa.Column("payment_status", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("company_id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=True),
        sa.Column("customer_name", sa.String(200), nullable=False),
        sa.Column("customer_address", sa.Text(), nullable=False),
        sa.Column("customer_phone", sa.String(30), nullable=False),
        sa.Column("customer_email", sa.String(120), nullable=False),
        sa.Column("customer_gstin", sa.String(30), nullable=True),
        sa.Column("customer_state", sa.String(100), nullable=False),
        sa.Column("customer_state_code", sa.String(10), nullable=False),
        sa.Column("subtotal", sa.Numeric(14, 2), nullable=False),
        sa.Column("cgst", sa.Numeric(14, 2), nullable=False),
        sa.Column("sgst", sa.Numeric(14, 2), nullable=False),
        sa.Column("igst", sa.Numeric(14, 2), nullable=False),
        sa.Column("total_gst", sa.Numeric(14, 2), nullable=False),
        sa.Column("round_off", sa.Numeric(14, 2), nullable=False),
        sa.Column("grand_total", sa.Numeric(14, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("owner_clerk_id", sa.String(255), nullable=True),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
    )
    op.create_index(
        "ix_invoices_owner_clerk_id",
        "invoices",
        ["owner_clerk_id"],
    )

    op.create_table(
        "invoice_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("invoice_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("hsn_sac", sa.String(30), nullable=False),
        sa.Column("unit", sa.String(30), nullable=False),
        sa.Column("quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("discount", sa.Numeric(5, 2), nullable=False),
        sa.Column("gst_rate", sa.Numeric(5, 2), nullable=False),
        sa.Column("line_total", sa.Numeric(14, 2), nullable=False),
        sa.Column("taxable", sa.Numeric(14, 2), nullable=False),
        sa.Column("cgst", sa.Numeric(14, 2), nullable=False),
        sa.Column("sgst", sa.Numeric(14, 2), nullable=False),
        sa.Column("igst", sa.Numeric(14, 2), nullable=False),
        sa.ForeignKeyConstraint(
            ["invoice_id"],
            ["invoices.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"]),
    )


def downgrade() -> None:
    op.drop_table("invoice_items")
    op.drop_index("ix_invoices_owner_clerk_id", table_name="invoices")
    op.drop_table("invoices")
    op.drop_index("ix_products_owner_clerk_id", table_name="products")
    op.drop_index("ix_products_name", table_name="products")
    op.drop_table("products")
    op.drop_index("ix_customers_owner_clerk_id", table_name="customers")
    op.drop_table("customers")
    op.drop_index("ix_companies_owner_clerk_id", table_name="companies")
    op.drop_table("companies")
