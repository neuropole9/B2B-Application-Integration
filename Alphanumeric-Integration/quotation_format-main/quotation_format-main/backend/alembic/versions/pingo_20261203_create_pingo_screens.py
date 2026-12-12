"""Create owner-scoped Pingo Screens quotation tables."""

import re
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "pingo_20261203"
down_revision: Union[str, Sequence[str], None] = "invoice_20261202_snapshots"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _normalize_check_expression(expression: str) -> str:
    return re.sub(r"[\s`()]", "", expression).lower()


def _create_table_if_missing(table_name: str, *elements: object) -> None:
    if op.get_context().as_sql:
        op.create_table(table_name, *elements)
        return

    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table(table_name):
        op.create_table(table_name, *elements)
        return

    expected_columns = {
        element.name: element
        for element in elements
        if isinstance(element, sa.Column)
    }
    actual_columns = {
        column["name"]: column for column in inspector.get_columns(table_name)
    }
    if set(actual_columns) != set(expected_columns):
        raise RuntimeError(
            f"Existing {table_name} columns do not match the Pingo Screens migration; "
            "inspect the table before repairing it."
        )

    for column_name, expected in expected_columns.items():
        actual = actual_columns[column_name]
        expected_type = expected.type.compile(dialect=bind.dialect)
        actual_type = actual["type"].compile(dialect=bind.dialect)
        if expected_type != actual_type or expected.nullable != actual["nullable"]:
            raise RuntimeError(
                f"Existing {table_name}.{column_name} does not match the "
                "Pingo Screens migration; inspect the table before repairing it."
            )

    expected_primary_key = tuple(
        column.name for column in expected_columns.values() if column.primary_key
    )
    actual_primary_key = tuple(
        inspector.get_pk_constraint(table_name).get("constrained_columns") or ()
    )
    if expected_primary_key != actual_primary_key:
        raise RuntimeError(
            f"Existing {table_name} primary key does not match the "
            "Pingo Screens migration; inspect the table before repairing it."
        )

    expected_unique_keys = {
        (column.name,)
        for column in expected_columns.values()
        if column.unique
    }
    expected_unique_keys.update(
        tuple(element.columns.keys())
        for element in elements
        if isinstance(element, sa.UniqueConstraint)
    )
    actual_unique_keys = {
        tuple(constraint["column_names"])
        for constraint in inspector.get_unique_constraints(table_name)
    }
    if expected_unique_keys != actual_unique_keys:
        raise RuntimeError(
            f"Existing {table_name} unique keys do not match the "
            "Pingo Screens migration; inspect the table before repairing it."
        )

    expected_foreign_keys = set()
    for column in expected_columns.values():
        for foreign_key in column.foreign_keys:
            target_table, target_column = foreign_key.target_fullname.split(".", 1)
            expected_foreign_keys.add(
                (
                    (column.name,),
                    target_table,
                    (target_column,),
                    (foreign_key.ondelete or "").upper(),
                )
            )
    actual_foreign_keys = {
        (
            tuple(constraint["constrained_columns"]),
            constraint["referred_table"],
            tuple(constraint["referred_columns"]),
            (constraint.get("options") or {}).get("ondelete", "").upper(),
        )
        for constraint in inspector.get_foreign_keys(table_name)
    }
    if expected_foreign_keys != actual_foreign_keys:
        raise RuntimeError(
            f"Existing {table_name} foreign keys do not match the "
            "Pingo Screens migration; inspect the table before repairing it."
        )

    expected_checks = {
        element.name: _normalize_check_expression(str(element.sqltext))
        for element in elements
        if isinstance(element, sa.CheckConstraint)
    }
    actual_checks = {
        constraint["name"]: _normalize_check_expression(constraint["sqltext"])
        for constraint in inspector.get_check_constraints(table_name)
    }
    unexpected_checks = set(actual_checks) - set(expected_checks)
    if unexpected_checks:
        raise RuntimeError(
            f"Existing {table_name} has unexpected check constraints; "
            "inspect the table before repairing it."
        )
    for constraint in elements:
        if not isinstance(constraint, sa.CheckConstraint):
            continue
        actual_expression = actual_checks.get(constraint.name)
        if actual_expression is None:
            op.create_check_constraint(
                constraint.name,
                table_name,
                constraint.sqltext,
            )
        elif actual_expression != expected_checks[constraint.name]:
            raise RuntimeError(
                f"Existing check constraint {constraint.name} does not match the "
                "Pingo Screens migration; inspect the table before repairing it."
            )

def _create_index_if_missing(
    index_name: str,
    table_name: str,
    columns: list[str],
) -> None:
    if op.get_context().as_sql:
        op.create_index(index_name, table_name, columns)
        return

    inspector = sa.inspect(op.get_bind())
    indexes = {index["name"]: index for index in inspector.get_indexes(table_name)}
    if index_name not in indexes:
        op.create_index(index_name, table_name, columns)
        return

    if indexes[index_name]["column_names"] != columns or indexes[index_name]["unique"]:
        raise RuntimeError(
            f"Existing index {index_name} does not match the Pingo Screens migration."
        )


def upgrade() -> None:
    _create_table_if_missing(
        "pingo_screens_organizations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("owner_clerk_id", sa.String(255), nullable=False, unique=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("legal_name", sa.String(240), nullable=False),
        sa.Column("settings", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    _create_table_if_missing(
        "pingo_screens_customers",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("pingo_screens_organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("company_name", sa.Text(), nullable=False),
        sa.Column("contact_person", sa.Text(), nullable=False, default=""),
        sa.Column("address", sa.Text(), nullable=False, default=""),
        sa.Column("email", sa.Text(), nullable=False, default=""),
        sa.Column("phone", sa.Text(), nullable=False, default=""),
        sa.Column("gstin", sa.Text(), nullable=True),
        sa.Column("archived", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("organization_id", "id", name="uq_pingo_customer_org_id"),
    )
    _create_index_if_missing(
        "ix_pingo_screens_customers_organization_id",
        "pingo_screens_customers",
        ["organization_id"],
    )

    _create_table_if_missing(
        "pingo_screens_quotations",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("pingo_screens_organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "customer_id",
            sa.String(64),
            sa.ForeignKey("pingo_screens_customers.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(16), nullable=False, server_default="draft"),
        sa.Column("quote_number", sa.String(100), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "parent_quote_id",
            sa.String(64),
            sa.ForeignKey("pingo_screens_quotations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("quote_date", sa.Date(), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("equipment", sa.JSON(), nullable=False),
        sa.Column("columns", sa.JSON(), nullable=False),
        sa.Column("rows", sa.JSON(), nullable=False),
        sa.Column("financial_config", sa.JSON(), nullable=False),
        sa.Column("sections", sa.JSON(), nullable=False),
        sa.Column("technical_specs", sa.JSON(), nullable=False),
        sa.Column("product_images", sa.JSON(), nullable=False),
        sa.Column("document", sa.JSON(), nullable=False),
        sa.Column("customer_snapshot", sa.JSON(), nullable=True),
        sa.Column("company_snapshot", sa.JSON(), nullable=True),
        sa.Column("issued_totals", sa.JSON(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_by", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "organization_id",
            "quote_number",
            "revision",
            name="uq_pingo_quote_number_revision",
        ),
        sa.CheckConstraint("revision >= 0", name="ck_pingo_quote_revision_nonnegative"),
        sa.CheckConstraint("JSON_LENGTH(`rows`) <= 10", name="ck_pingo_quote_rows_limit"),
        sa.CheckConstraint("JSON_LENGTH(`columns`) <= 8", name="ck_pingo_quote_columns_limit"),
    )
    _create_index_if_missing(
        "ix_pingo_screens_quotations_organization_id",
        "pingo_screens_quotations",
        ["organization_id"],
    )
    _create_index_if_missing(
        "ix_pingo_screens_quotations_customer_id",
        "pingo_screens_quotations",
        ["customer_id"],
    )

    _create_table_if_missing(
        "pingo_screens_issued_documents",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "quotation_id",
            sa.String(64),
            sa.ForeignKey("pingo_screens_quotations.id", ondelete="RESTRICT"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "organization_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("pingo_screens_organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("storage_path", sa.String(255), nullable=False, unique=True),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("pdf_bytes", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    _create_index_if_missing(
        "ix_pingo_screens_issued_documents_organization_id",
        "pingo_screens_issued_documents",
        ["organization_id"],
    )

    _create_table_if_missing(
        "pingo_screens_audit_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "organization_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("pingo_screens_organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("actor_id", sa.String(255), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("target_table", sa.String(100), nullable=False),
        sa.Column("target_id", sa.String(64), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    _create_index_if_missing(
        "ix_pingo_screens_audit_events_organization_id",
        "pingo_screens_audit_events",
        ["organization_id"],
    )


def downgrade() -> None:
    op.drop_table("pingo_screens_audit_events")
    op.drop_index(
        "ix_pingo_screens_issued_documents_organization_id",
        table_name="pingo_screens_issued_documents",
    )
    op.drop_table("pingo_screens_issued_documents")
    op.drop_index(
        "ix_pingo_screens_quotations_customer_id",
        table_name="pingo_screens_quotations",
    )
    op.drop_index(
        "ix_pingo_screens_quotations_organization_id",
        table_name="pingo_screens_quotations",
    )
    op.drop_table("pingo_screens_quotations")
    op.drop_index(
        "ix_pingo_screens_customers_organization_id",
        table_name="pingo_screens_customers",
    )
    op.drop_table("pingo_screens_customers")
    op.drop_table("pingo_screens_organizations")
