"""Add interview schedule text on cvs table.

Revision ID: e8f1a2b3c4d5
Revises: f19a72bce064
"""

import sqlalchemy as sa
from alembic import op

revision = 'e8f1a2b3c4d5'
down_revision = 'f19a72bce064'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'cvs',
        sa.Column('interview_schedule', sa.String(length=2000), nullable=True),
    )


def downgrade() -> None:
    op.drop_column('cvs', 'interview_schedule')