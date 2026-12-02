"""Drop expected_salary, currency, available_from from cvs table.

These fields are no longer collected during CV extraction and are removed
from the domain model, DTOs, and Gemini schema.

Revision ID: i01d5f6a7b8c9
Revises: h02_cv_v2_enrichment_columns
Create Date: 2026-12-02
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB  # noqa: F401

# Keep the revision id short: alembic_version.version_num is varchar(32).
revision = 'i01d5f6a7b8c9'
down_revision = 'h02_cv_v2_enrichment_columns'
branch_labels = None
depends_on = None

_TABLE = 'cvs'


def upgrade() -> None:
    op.drop_column(_TABLE, 'expected_salary')
    op.drop_column(_TABLE, 'currency')
    op.drop_column(_TABLE, 'available_from')


def downgrade() -> None:
    op.add_column(
        _TABLE,
        sa.Column('available_from', sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        _TABLE,
        sa.Column('currency', sa.String(length=10), nullable=True),
    )
    op.add_column(
        _TABLE,
        sa.Column('expected_salary', sa.Numeric(precision=12, scale=2), nullable=True),
    )
