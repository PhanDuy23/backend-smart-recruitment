"""Deduplicate candidates by contact and add unique indexes.

Two concurrent extraction jobs could previously resolve the same email/phone
to two different candidate rows (no constraint existed). This migration:

1. Merges duplicate candidates (same lower(email), then same phone_number),
   keeping the oldest non-deleted row and repointing ``cvs.candidate_id``.
2. Creates partial unique indexes so concurrent inserts collide at the DB
   level instead of silently duplicating candidates.

Revision ID: j01b7c2d9e4f1
Revises: i01d5f6a7b8c9
Create Date: 2026-12-03
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import text

# Keep the revision id short: alembic_version.version_num is varchar(32).
revision = 'j01b7c2d9e4f1'
down_revision = 'i01d5f6a7b8c9'
branch_labels = None
depends_on = None

_PAIRS_EMAIL = """
WITH ranked AS (
    SELECT id, lower(email) AS key,
           ROW_NUMBER() OVER (
               PARTITION BY lower(email)
               ORDER BY (deleted_at IS NULL) DESC, created_at, id
           ) AS rn
    FROM candidates
    WHERE email IS NOT NULL
),
pairs AS (
    SELECT r.id AS loser, k.id AS keeper
    FROM ranked r
    JOIN ranked k ON r.key = k.key AND k.rn = 1
    WHERE r.rn > 1
)
UPDATE cvs SET candidate_id = p.keeper
FROM pairs p
WHERE cvs.candidate_id = p.loser
"""

_DELETE_EMAIL = """
WITH ranked AS (
    SELECT id, lower(email) AS key,
           ROW_NUMBER() OVER (
               PARTITION BY lower(email)
               ORDER BY (deleted_at IS NULL) DESC, created_at, id
           ) AS rn
    FROM candidates
    WHERE email IS NOT NULL
),
pairs AS (
    SELECT r.id AS loser, k.id AS keeper
    FROM ranked r
    JOIN ranked k ON r.key = k.key AND k.rn = 1
    WHERE r.rn > 1
)
DELETE FROM candidates c
USING pairs p
WHERE c.id = p.loser
"""

_PAIRS_PHONE = """
WITH ranked AS (
    SELECT id, phone_number AS key,
           ROW_NUMBER() OVER (
               PARTITION BY phone_number
               ORDER BY (deleted_at IS NULL) DESC, created_at, id
           ) AS rn
    FROM candidates
    WHERE phone_number IS NOT NULL
),
pairs AS (
    SELECT r.id AS loser, k.id AS keeper
    FROM ranked r
    JOIN ranked k ON r.key = k.key AND k.rn = 1
    WHERE r.rn > 1
)
UPDATE cvs SET candidate_id = p.keeper
FROM pairs p
WHERE cvs.candidate_id = p.loser
"""

_DELETE_PHONE = """
WITH ranked AS (
    SELECT id, phone_number AS key,
           ROW_NUMBER() OVER (
               PARTITION BY phone_number
               ORDER BY (deleted_at IS NULL) DESC, created_at, id
           ) AS rn
    FROM candidates
    WHERE phone_number IS NOT NULL
),
pairs AS (
    SELECT r.id AS loser, k.id AS keeper
    FROM ranked r
    JOIN ranked k ON r.key = k.key AND k.rn = 1
    WHERE r.rn > 1
)
DELETE FROM candidates c
USING pairs p
WHERE c.id = p.loser
"""


def upgrade() -> None:
    connection = op.get_bind()
    # Merge email duplicates first, then phone duplicates on the survivors.
    connection.execute(text(_PAIRS_EMAIL))
    connection.execute(text(_DELETE_EMAIL))
    connection.execute(text(_PAIRS_PHONE))
    connection.execute(text(_DELETE_PHONE))
    op.create_index(
        'uq_candidates_email',
        'candidates',
        [sa.text('lower(email)')],
        unique=True,
        postgresql_where=sa.text('email IS NOT NULL'),
        sqlite_where=sa.text('email IS NOT NULL'),
    )
    op.create_index(
        'uq_candidates_phone',
        'candidates',
        ['phone_number'],
        unique=True,
        postgresql_where=sa.text('phone_number IS NOT NULL'),
        sqlite_where=sa.text('phone_number IS NOT NULL'),
    )


def downgrade() -> None:
    # Merged rows are not restorable; only the constraints are removed.
    op.drop_index('uq_candidates_phone', table_name='candidates')
    op.drop_index('uq_candidates_email', table_name='candidates')
