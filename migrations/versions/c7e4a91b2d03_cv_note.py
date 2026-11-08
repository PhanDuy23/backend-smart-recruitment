"""Add HR note field on cvs table.

Revision ID: c7e4a91b2d03
Revises: b2c3d4e5f6a7
"""

import sqlalchemy as sa
from alembic import op

revision = 'c7e4a91b2d03'
down_revision = 'b2c3d4e5f6a7'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('cvs', sa.Column('note', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('cvs', 'note')
