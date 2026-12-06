"""Change skills.skill_type from Postgres enum to VARCHAR(50).

The old ``skilltype`` enum had two values (TECHNICAL, SOFT).  The new column
is a plain VARCHAR(50) that stores category strings from skill_categories.json
(frontend, backend, database, devops, data, mobile, testing, soft, other).

Existing rows are migrated:
  TECHNICAL → 'other'  (conservative fallback; enrichment will refine on
                         next extraction run)
  SOFT      → 'soft'

Revision ID: m01_skills_type_varchar
Revises: l01_cvstatus_uppercase
"""

import sqlalchemy as sa
from alembic import op

revision = 'm01_skills_type_varchar'
down_revision = 'l01_cvstatus_uppercase'
branch_labels = None
depends_on = None

_OLD_ENUM = 'skilltype'
_DEFAULT = 'other'


def upgrade() -> None:
    bind = op.get_bind()

    # 1. Add a temporary VARCHAR column.
    bind.execute(sa.text(
        "ALTER TABLE skills ADD COLUMN skill_type_new VARCHAR(50) NOT NULL DEFAULT 'other'"
    ))

    # 2. Migrate existing values.
    bind.execute(sa.text(
        "UPDATE skills SET skill_type_new = CASE "
        "  WHEN skill_type::text = 'SOFT' THEN 'soft' "
        "  ELSE 'other' "
        "END"
    ))

    # 3. Drop the old enum column and rename the new one.
    bind.execute(sa.text('ALTER TABLE skills DROP COLUMN skill_type'))
    bind.execute(sa.text('ALTER TABLE skills RENAME COLUMN skill_type_new TO skill_type'))

    # 4. Drop the now-unused enum type (ignore if it doesn't exist).
    bind.execute(sa.text(f'DROP TYPE IF EXISTS {_OLD_ENUM}'))


def downgrade() -> None:
    # Recreating the enum and mapping back is lossy — intentional no-op.
    pass
