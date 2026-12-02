"""Add cv_structured_json column to cvs table.

Revision ID: h01_cv_structured_json
Revises: 71e2f2510969
Create Date: 2026-12-01
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = 'h01_cv_structured_json'
down_revision = '71e2f2510969'
branch_labels = None
depends_on = None

_TABLE = 'cvs'


def upgrade() -> None:
    op.add_column(
        _TABLE,
        sa.Column(
            'cv_structured_json',
            JSONB(),
            nullable=True,
            comment=(
                'Enriched cv_structured snapshot — output cua extraction + enrichment pipeline. '
                'Dung truc tiep cho scoring ma khong can join bang.'
            ),
        ),
    )


def downgrade() -> None:
    op.drop_column(_TABLE, 'cv_structured_json')
