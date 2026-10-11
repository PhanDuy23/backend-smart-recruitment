"""Allow extracted CV sections with unknown names.

Revision ID: 7be42c6a109d
Revises: 3640515d393f
"""

# Alembic loads revision files directly; they are not importable packages.
# ruff: noqa: INP001

import sqlalchemy as sa
from alembic import op

revision = '7be42c6a109d'
down_revision = '3640515d393f'
branch_labels = None
depends_on = None

_COLUMNS = (
    ('educations', 'institution'),
    ('work_experiences', 'company_name'),
    ('work_experiences', 'position'),
    ('projects', 'name'),
    ('certificates', 'name'),
)


def upgrade() -> None:
    for table, column in _COLUMNS:
        with op.batch_alter_table(table) as batch:
            batch.alter_column(column, existing_type=sa.String(255), nullable=True)


def downgrade() -> None:
    # Existing NULLs must be resolved before restoring NOT NULL constraints.
    for table, column in reversed(_COLUMNS):
        with op.batch_alter_table(table) as batch:
            batch.alter_column(column, existing_type=sa.String(255), nullable=False)
