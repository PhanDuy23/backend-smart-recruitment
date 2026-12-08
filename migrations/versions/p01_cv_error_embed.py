"""CV error_reason column and embedding_failed processing status."""

from alembic import op

revision = 'p01_cv_error_embed'
down_revision = 'o01_cv_final_score_column'
branch_labels = None
depends_on = None


def upgrade():
    with op.get_context().autocommit_block():
        op.execute(
            "ALTER TYPE cvprocessingstatus ADD VALUE IF NOT EXISTS 'embedding_failed'"
        )
    op.execute('ALTER TABLE cvs ADD COLUMN IF NOT EXISTS error_reason TEXT')


def downgrade():
    op.drop_column('cvs', 'error_reason')
    # PostgreSQL enum values are intentionally retained.