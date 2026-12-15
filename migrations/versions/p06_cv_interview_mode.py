"""Add interview_mode and interview_location columns to cvs table.

Revision ID: p06_cv_interview_mode
Revises: p01_cv_error_embed, p05_pi_improvement
"""

from alembic import op

revision = 'p06_cv_interview_mode'
down_revision = ('p01_cv_error_embed', 'p05_pi_improvement')
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        'ALTER TABLE cvs ADD COLUMN IF NOT EXISTS interview_mode VARCHAR(50)'
    )
    op.execute(
        'ALTER TABLE cvs ADD COLUMN IF NOT EXISTS interview_location VARCHAR(500)'
    )


def downgrade() -> None:
    op.drop_column('cvs', 'interview_location')
    op.drop_column('cvs', 'interview_mode')
