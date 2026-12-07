"""Add cvs.final_score (NUMERIC 5,2) for fast sort/filter.

cvs.score (JSONB) vẫn giữ nguyên — lưu toàn bộ ScoringResult.
cvs.final_score lưu riêng điểm tổng để:
  - ORDER BY final_score DESC không kéo JSONB
  - Có thể đánh index (ix_cvs_final_score)
  - Filter nhanh theo ngưỡng điểm tối thiểu

Revision ID: o01_cv_final_score_column
Revises: n01_cv_level_string_and_score
"""

import sqlalchemy as sa
from alembic import op

revision = 'o01_cv_final_score_column'
down_revision = 'n01_cv_level_string_and_score'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'cvs',
        sa.Column('final_score', sa.Numeric(5, 2), nullable=True),
    )
    op.create_index('ix_cvs_final_score', 'cvs', ['final_score'])


def downgrade() -> None:
    op.drop_index('ix_cvs_final_score', table_name='cvs')
    op.drop_column('cvs', 'final_score')
