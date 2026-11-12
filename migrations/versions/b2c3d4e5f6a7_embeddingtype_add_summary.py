"""Add SUMMARY to embeddingtype enum for CV summary embeddings

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
"""

from alembic import op


revision = 'b2c3d4e5f6a7'
down_revision = 'a1b2c3d4e5f6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Native PG enum from 7963bb9c721b uses uppercase labels (PROFILE, SKILLS, ...).
    # Cv embeddings for summary use EmbeddingType.SUMMARY → stored label SUMMARY.
    op.execute("ALTER TYPE embeddingtype ADD VALUE 'SUMMARY'")


def downgrade() -> None:
    # PostgreSQL cannot DROP enum values safely; leaving type extended is the norm.
    pass
