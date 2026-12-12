"""Compatibility continuation for the earlier Lighting consolidation.

Revision ID: 65b397609f5f
Revises: cb4ebdad8ec1

The consolidation is performed by cb4ebdad8ec1, which also handles databases
where the expected legacy Lighting tables were never created.
"""

from typing import Sequence, Union

revision: str = "65b397609f5f"
down_revision: Union[str, Sequence[str], None] = "cb4ebdad8ec1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
