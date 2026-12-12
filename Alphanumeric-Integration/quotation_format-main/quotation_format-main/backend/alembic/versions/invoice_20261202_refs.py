"""Add optional delivery and reference details to invoices."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "invoice_20261202_refs"
down_revision: Union[str, Sequence[str], None] = "invoice_20261202"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("invoices", sa.Column("delivery_note", sa.Text(), nullable=True))
    op.add_column("invoices", sa.Column("reference_no", sa.Text(), nullable=True))
    op.add_column("invoices", sa.Column("reference_date", sa.Date(), nullable=True))
    op.add_column("invoices", sa.Column("other_references", sa.Text(), nullable=True))
    op.add_column("invoices", sa.Column("buyers_order_no", sa.Text(), nullable=True))
    op.add_column("invoices", sa.Column("buyers_order_date", sa.Date(), nullable=True))
    op.add_column("invoices", sa.Column("dispatch_document_no", sa.Text(), nullable=True))
    op.add_column("invoices", sa.Column("delivery_note_date", sa.Date(), nullable=True))
    op.add_column("invoices", sa.Column("dispatched_through", sa.Text(), nullable=True))
    op.add_column("invoices", sa.Column("destination", sa.Text(), nullable=True))
    op.add_column("invoices", sa.Column("terms_of_delivery", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("invoices", "terms_of_delivery")
    op.drop_column("invoices", "destination")
    op.drop_column("invoices", "dispatched_through")
    op.drop_column("invoices", "delivery_note_date")
    op.drop_column("invoices", "dispatch_document_no")
    op.drop_column("invoices", "buyers_order_date")
    op.drop_column("invoices", "buyers_order_no")
    op.drop_column("invoices", "other_references")
    op.drop_column("invoices", "reference_date")
    op.drop_column("invoices", "reference_no")
    op.drop_column("invoices", "delivery_note")
