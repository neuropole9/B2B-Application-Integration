"""Store invoice signature references without signing existing invoices."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "invoice_20261208_signature"
down_revision: Union[str, Sequence[str], None] = (
    "invoice_20261202_snapshots"
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "invoices",
        sa.Column("signature_path", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("invoices", "signature_path")
