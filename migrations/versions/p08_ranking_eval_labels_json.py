"""Add ranking_eval_labels_json to recruitment_sessions for ranking GT labels.

Revision ID: p08_ranking_eval_labels
Revises: p07_extraction_baseline
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = 'p08_ranking_eval_labels'
down_revision = 'p07_extraction_baseline'
branch_labels = None
depends_on = None

_TABLE = 'recruitment_sessions'


def upgrade() -> None:
    op.add_column(
        _TABLE,
        sa.Column('ranking_eval_labels_json', JSONB(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column(_TABLE, 'ranking_eval_labels_json')