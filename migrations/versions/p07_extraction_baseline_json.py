"""Add extraction_baseline_json to cvs for CV extract accuracy evaluation.

Revision ID: p07_extraction_baseline
Revises: p06_cv_interview_mode
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = 'p07_extraction_baseline'
down_revision = 'p06_cv_interview_mode'
branch_labels = None
depends_on = None

_TABLE = 'cvs'


def upgrade() -> None:
    op.add_column(
        _TABLE,
        sa.Column('extraction_baseline_json', JSONB(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column(_TABLE, 'extraction_baseline_json')