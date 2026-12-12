"""Create or consolidate the Lighting quotation schema.

Revision ID: cb4ebdad8ec1
Revises: 4e130e87143f
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "cb4ebdad8ec1"
down_revision: Union[str, Sequence[str], None] = "4e130e87143f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _create_final_lighting_table() -> None:
    op.create_table(
        "lighting_quotations",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("quotation_number", sa.String(120), nullable=False),
        sa.Column("quotation_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("customer", sa.JSON(), nullable=False),
        sa.Column("products", sa.JSON(), nullable=False),
        sa.Column("cover_image", sa.Text(), nullable=True),
        sa.Column("closing_image", sa.Text(), nullable=True),
        sa.Column("commercial", sa.JSON(), nullable=False),
        sa.Column("terms_and_conditions", sa.JSON(), nullable=False),
        sa.Column("bank_details", sa.JSON(), nullable=False),
        sa.Column("signature_image", sa.Text(), nullable=True),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("created_by", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_lighting_quotations_quotation_number",
        "lighting_quotations",
        ["quotation_number"],
        unique=True,
    )
    op.create_index(
        "ix_lighting_quotations_status",
        "lighting_quotations",
        ["status"],
        unique=False,
    )
    op.create_index(
        "ix_lighting_quotations_created_by",
        "lighting_quotations",
        ["created_by"],
        unique=False,
    )


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    has_quotations = inspector.has_table("lighting_quotations")
    has_products = inspector.has_table("lighting_quotation_products")

    if not has_quotations:
        _create_final_lighting_table()
        return

    quotation_columns = {
        column["name"]
        for column in inspector.get_columns("lighting_quotations")
    }

    if "products" in quotation_columns:
        if has_products:
            product_count = op.get_bind().execute(
                sa.text("SELECT COUNT(*) FROM lighting_quotation_products")
            ).scalar_one()
            if product_count:
                raise RuntimeError(
                    "Cannot remove the legacy Lighting products table because "
                    "it contains records."
                )
            op.drop_table("lighting_quotation_products")
        return

    if not has_products:
        quotation_count = op.get_bind().execute(
            sa.text("SELECT COUNT(*) FROM lighting_quotations")
        ).scalar_one()
        if quotation_count:
            raise RuntimeError(
                "Lighting quotations exist without their products table. "
                "A data-preserving migration is required."
            )
        op.add_column(
            "lighting_quotations",
            sa.Column("products", sa.JSON(), nullable=False),
        )
        return

    product_count = op.get_bind().execute(
        sa.text("SELECT COUNT(*) FROM lighting_quotation_products")
    ).scalar_one()
    if product_count:
        raise RuntimeError(
            "Cannot consolidate Lighting products automatically: "
            "lighting_quotation_products contains data."
        )

    op.add_column(
        "lighting_quotations",
        sa.Column("products", sa.JSON(), nullable=True),
    )
    op.get_bind().execute(
        sa.text(
            "UPDATE lighting_quotations SET products = :empty_products "
            "WHERE products IS NULL"
        ).bindparams(
            sa.bindparam("empty_products", value=[], type_=sa.JSON())
        )
    )
    op.alter_column(
        "lighting_quotations",
        "products",
        existing_type=sa.JSON(),
        nullable=False,
    )
    op.drop_table("lighting_quotation_products")


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("lighting_quotations"):
        return

    quotation_columns = {
        column["name"]
        for column in inspector.get_columns("lighting_quotations")
    }
    if "products" not in quotation_columns:
        return

    result = op.get_bind().execute(
        sa.text("SELECT products FROM lighting_quotations")
    )
    if any(row[0] for row in result):
        raise RuntimeError(
            "Cannot downgrade safely because Lighting quotations contain products."
        )

    op.create_table(
        "lighting_quotation_products",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("quotation_id", sa.String(36), nullable=False),
        sa.Column("model_number", sa.String(150), nullable=False),
        sa.Column("product_name", sa.String(255), nullable=False),
        sa.Column("image_1", sa.Text(), nullable=True),
        sa.Column("image_2", sa.Text(), nullable=True),
        sa.Column("specifications", sa.JSON(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(14, 2), nullable=False),
        sa.Column("total", sa.Numeric(14, 2), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["quotation_id"],
            ["lighting_quotations.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_lighting_quotation_products_quotation_id",
        "lighting_quotation_products",
        ["quotation_id"],
        unique=False,
    )
    op.drop_column("lighting_quotations", "products")
