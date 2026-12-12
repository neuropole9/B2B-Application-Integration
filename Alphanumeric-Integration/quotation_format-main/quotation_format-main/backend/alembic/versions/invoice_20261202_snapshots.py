"""Store invoice snapshots and safely backfill existing invoices."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "invoice_20261202_snapshots"
down_revision: Union[str, Sequence[str], None] = "invoice_20261202_refs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = (
        ("company_name", sa.String(200)),
        ("company_address", sa.Text()),
        ("company_gstin", sa.String(30)),
        ("company_state", sa.String(100)),
        ("company_state_code", sa.String(10)),
        ("company_phone", sa.String(30)),
        ("company_email", sa.String(120)),
        ("consignee_name", sa.String(200)),
        ("consignee_address", sa.Text()),
        ("consignee_gstin", sa.String(30)),
        ("consignee_state", sa.String(100)),
        ("consignee_state_code", sa.String(10)),
        ("consignee_phone", sa.String(30)),
        ("consignee_email", sa.String(120)),
        ("bank_account_holder", sa.String(200)),
        ("bank_name", sa.String(100)),
        ("bank_account_number", sa.String(40)),
        ("bank_branch", sa.String(100)),
        ("bank_ifsc", sa.String(20)),
        ("declarations", sa.JSON()),
    )
    existing_columns = {
        column["name"] for column in sa.inspect(bind).get_columns("invoices")
    }
    for name, column_type in columns:
        if name not in existing_columns:
            op.add_column(
                "invoices",
                sa.Column(name, column_type, nullable=True),
            )
    if "same_as_billing" not in existing_columns:
        op.add_column(
            "invoices",
            sa.Column(
                "same_as_billing",
                sa.Boolean(),
                nullable=False,
                server_default=sa.true(),
            ),
        )

    invoices = sa.table(
        "invoices",
        sa.column("id", sa.Integer()),
        sa.column("company_id", sa.Integer()),
        sa.column("customer_name", sa.String(200)),
        sa.column("customer_address", sa.Text()),
        sa.column("customer_gstin", sa.String(30)),
        sa.column("customer_state", sa.String(100)),
        sa.column("customer_state_code", sa.String(10)),
        sa.column("customer_phone", sa.String(30)),
        sa.column("customer_email", sa.String(120)),
        sa.column("company_name", sa.String(200)),
        sa.column("company_address", sa.Text()),
        sa.column("company_gstin", sa.String(30)),
        sa.column("company_state", sa.String(100)),
        sa.column("company_state_code", sa.String(10)),
        sa.column("company_phone", sa.String(30)),
        sa.column("company_email", sa.String(120)),
        sa.column("consignee_name", sa.String(200)),
        sa.column("consignee_address", sa.Text()),
        sa.column("consignee_gstin", sa.String(30)),
        sa.column("consignee_state", sa.String(100)),
        sa.column("consignee_state_code", sa.String(10)),
        sa.column("consignee_phone", sa.String(30)),
        sa.column("consignee_email", sa.String(120)),
        sa.column("bank_account_holder", sa.String(200)),
        sa.column("bank_name", sa.String(100)),
        sa.column("bank_account_number", sa.String(40)),
        sa.column("bank_branch", sa.String(100)),
        sa.column("bank_ifsc", sa.String(20)),
        sa.column("same_as_billing", sa.Boolean()),
    )
    companies = sa.table(
        "companies",
        sa.column("id", sa.Integer()),
        sa.column("name", sa.String(200)),
        sa.column("address", sa.Text()),
        sa.column("gstin", sa.String(30)),
        sa.column("state", sa.String(100)),
        sa.column("state_code", sa.String(10)),
        sa.column("phone", sa.String(30)),
        sa.column("email", sa.String(120)),
        sa.column("account_holder", sa.String(200)),
        sa.column("bank_name", sa.String(100)),
        sa.column("account_number", sa.String(40)),
        sa.column("branch", sa.String(100)),
        sa.column("ifsc", sa.String(20)),
    )
    company_backfills = {
        "company_name": "name",
        "company_address": "address",
        "company_gstin": "gstin",
        "company_state": "state",
        "company_state_code": "state_code",
        "company_phone": "phone",
        "company_email": "email",
        "bank_account_holder": "account_holder",
        "bank_name": "bank_name",
        "bank_account_number": "account_number",
        "bank_branch": "branch",
        "bank_ifsc": "ifsc",
    }
    consignee_backfills = {
        "consignee_name": "customer_name",
        "consignee_address": "customer_address",
        "consignee_gstin": "customer_gstin",
        "consignee_state": "customer_state",
        "consignee_state_code": "customer_state_code",
        "consignee_phone": "customer_phone",
        "consignee_email": "customer_email",
    }
    rows = bind.execute(
        sa.select(
            invoices.c.id,
            invoices.c.same_as_billing,
            *[invoices.c[field] for field in company_backfills],
            *[invoices.c[field] for field in consignee_backfills],
            *[
                getattr(companies.c, field).label(f"source_{field}")
                for field in set(company_backfills.values())
            ],
            *[
                invoices.c[field]
                for field in set(consignee_backfills.values())
            ],
        ).select_from(
            invoices.join(companies, invoices.c.company_id == companies.c.id)
        )
    ).mappings().all()

    for row in rows:
        values = {}
        for invoice_field, company_field in company_backfills.items():
            if row[invoice_field] is None:
                values[invoice_field] = row[f"source_{company_field}"]
        for invoice_field, customer_field in consignee_backfills.items():
            if row[invoice_field] is None:
                values[invoice_field] = row[customer_field]
        if row["same_as_billing"] is None:
            values["same_as_billing"] = True
        if values:
            bind.execute(
                sa.update(invoices)
                .where(invoices.c.id == row["id"])
                .values(**values)
            )


def downgrade() -> None:
    op.drop_column("invoices", "same_as_billing")
    op.drop_column("invoices", "declarations")
    op.drop_column("invoices", "bank_ifsc")
    op.drop_column("invoices", "bank_branch")
    op.drop_column("invoices", "bank_account_number")
    op.drop_column("invoices", "bank_name")
    op.drop_column("invoices", "bank_account_holder")
    op.drop_column("invoices", "consignee_email")
    op.drop_column("invoices", "consignee_phone")
    op.drop_column("invoices", "consignee_state_code")
    op.drop_column("invoices", "consignee_state")
    op.drop_column("invoices", "consignee_gstin")
    op.drop_column("invoices", "consignee_address")
    op.drop_column("invoices", "consignee_name")
    op.drop_column("invoices", "company_email")
    op.drop_column("invoices", "company_phone")
    op.drop_column("invoices", "company_state_code")
    op.drop_column("invoices", "company_state")
    op.drop_column("invoices", "company_gstin")
    op.drop_column("invoices", "company_address")
    op.drop_column("invoices", "company_name")
