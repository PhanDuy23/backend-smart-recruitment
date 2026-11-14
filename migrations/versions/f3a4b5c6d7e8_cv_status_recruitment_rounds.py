"""Extend cvstatus enum with CV / interview round outcomes.

Revision ID: f3a4b5c6d7e8
Revises: e8f1a2b3c4d5
"""

from alembic import op

revision = 'f3a4b5c6d7e8'
down_revision = 'e8f1a2b3c4d5'
branch_labels = None
depends_on = None

_NEW_VALUES = (
    'cv_passed',
    'cv_failed',
    'interview_passed',
    'interview_failed',
)


def upgrade() -> None:
    with op.get_context().autocommit_block():
        for value in _NEW_VALUES:
            op.execute(
                f"ALTER TYPE cvstatus ADD VALUE IF NOT EXISTS '{value}'"
            )


def downgrade() -> None:
    pass