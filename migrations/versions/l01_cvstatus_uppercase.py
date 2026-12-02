"""Migrate cvstatus enum to all-uppercase labels.

Renames the existing ``cvstatus`` type (which has lowercase values
cv_passed, cv_failed, interview_passed, interview_failed and mixed DRAFT /
ACTIVE / ARCHIVED) to a temporary name, creates a new ``cvstatus`` type
with the canonical all-uppercase set, migrates the ``cvs.status`` column,
then drops the old type.

Revision ID: l01_cvstatus_uppercase
Revises: k01_offers
"""

import sqlalchemy as sa
from alembic import op

revision = 'l01_cvstatus_uppercase'
down_revision = 'k01_offers'
branch_labels = None
depends_on = None

_UPPERCASE_VALUES = (
    'DRAFT',
    'ACTIVE',
    'ARCHIVED',
    'CV_PASSED',
    'CV_FAILED',
    'INTERVIEW_PASSED',
    'INTERVIEW_FAILED',
    'HIRED',
)

# Map lowercase (and old mixed-case) DB labels to new uppercase labels.
_LABEL_MAP = {
    'DRAFT': 'DRAFT',
    'ACTIVE': 'ACTIVE',
    'ARCHIVED': 'ARCHIVED',
    'cv_passed': 'CV_PASSED',
    'cv_failed': 'CV_FAILED',
    'interview_passed': 'INTERVIEW_PASSED',
    'interview_failed': 'INTERVIEW_FAILED',
    'hired': 'HIRED',
    'HIRED': 'HIRED',
}


def _current_labels(conn: sa.engine.Connection) -> list[str]:
    result = conn.execute(
        sa.text(
            'SELECT e.enumlabel FROM pg_enum e '
            'JOIN pg_type t ON t.oid = e.enumtypid '
            "WHERE t.typname = 'cvstatus' ORDER BY e.enumsortorder"
        )
    )
    return [row[0] for row in result]


def upgrade() -> None:
    bind = op.get_bind()
    current = _current_labels(bind)

    if set(current) == set(_UPPERCASE_VALUES):
        return  # already clean (idempotent)

    values_sql = ', '.join(f"'{v}'" for v in _UPPERCASE_VALUES)

    # 1. Rename old type so we can create a new one with the same name.
    bind.execute(sa.text('ALTER TYPE cvstatus RENAME TO cvstatus_old'))

    # 2. Create new all-uppercase type.
    bind.execute(sa.text(f'CREATE TYPE cvstatus AS ENUM ({values_sql})'))

    # 3. Convert the column using a CASE expression to remap old → new labels.
    when_clauses = ' '.join(
        f"WHEN status::text = '{old}' THEN '{new}'::cvstatus"
        for old, new in _LABEL_MAP.items()
        if old in current
    )
    bind.execute(
        sa.text(
            f'ALTER TABLE cvs ALTER COLUMN status TYPE cvstatus '
            f'USING (CASE {when_clauses} ELSE status::text::cvstatus END)'
        )
    )

    # 4. Drop the old type.
    bind.execute(sa.text('DROP TYPE cvstatus_old'))


def downgrade() -> None:
    # Rebuilding lowercase values is not safe (data loss risk).
    # Downgrade is intentionally a no-op; run a manual rollback if needed.
    pass
