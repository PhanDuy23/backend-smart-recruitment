"""Persist OCR review/queue metadata on existing CV files; no new table."""

from alembic import op

revision = 'e13db56fa789'
down_revision = 'd02ca45ef678'
branch_labels = None
depends_on = None


def upgrade():
    with op.get_context().autocommit_block():
        op.execute(
            "ALTER TYPE cvprocessingstatus ADD VALUE IF NOT EXISTS 'REVIEW_REQUIRED'"
        )
        for label in ('PNG', 'JPG', 'JPEG', 'WEBP'):
            op.execute(f"ALTER TYPE cvfiletype ADD VALUE IF NOT EXISTS '{label}'")
    op.execute('ALTER TABLE cv_files ADD COLUMN IF NOT EXISTS extraction_report JSONB')


def downgrade():
    op.drop_column('cv_files', 'extraction_report')
    # PostgreSQL enum values are intentionally retained (other records may use them).
