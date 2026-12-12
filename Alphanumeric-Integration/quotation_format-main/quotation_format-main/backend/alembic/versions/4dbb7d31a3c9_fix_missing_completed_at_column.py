"""fix missing completed at column

Revision ID: 4dbb7d31a3c9
Revises: 023dcc78f5f8
Create Date: 2026-11-03 13:07:13.864403

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4dbb7d31a3c9'
down_revision: Union[str, Sequence[str], None] = '023dcc78f5f8'    
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "projects",
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("projects", "completed_at")