"""Add cvs.level (VARCHAR 50) and cvs.score (JSONB).

- ``level``: seniority string extracted/assigned (e.g. "Fresher", "Junior",
  "Senior"). Nullable — populated later by extraction or HR.
- ``score``: JSON object storing computed scoring data (e.g. match scores,
  component breakdowns). Nullable — populated by scoring pipeline.

Revision ID: n01_cv_level_string_and_score
Revises: m01_skills_type_varchar
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = 'n01_cv_level_string_and_score'
down_revision = 'm01_skills_type_varchar'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('cvs', sa.Column('level', sa.String(50), nullable=True))
    op.add_column('cvs', sa.Column('score', postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column('cvs', 'score')
    op.drop_column('cvs', 'level')
