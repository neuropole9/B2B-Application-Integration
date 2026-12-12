"""Add quotation inquiries to the existing project management database.

Revision ID: a91fe7603d42
Revises: 4dbb7d31a3c9
"""
from alembic import op
import sqlalchemy as sa

revision = 'a91fe7603d42'
down_revision = '4dbb7d31a3c9'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        'inquiries',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('status', sa.String(50), nullable=False),
        sa.Column('customer', sa.JSON(), nullable=False),
        sa.Column('floors', sa.JSON(), nullable=False),
        sa.Column('items', sa.JSON(), nullable=False),
        sa.Column('terms', sa.JSON(), nullable=False),
        sa.Column('created_by', sa.String(255), nullable=True),
    )

    op.create_index(
        'ix_inquiries_created_by',
        'inquiries',
        ['created_by']
    )

def downgrade():
    op.drop_index('ix_inquiries_created_by', table_name='inquiries')
    op.drop_table('inquiries')
