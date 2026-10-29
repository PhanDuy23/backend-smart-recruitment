"""Track imported Gmail attachments to prevent duplicate CVs."""

import sqlalchemy as sa
from alembic import op

revision = 'ab32d901e672'
down_revision = 'f25c8e03b721'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'gmail_cv_imports',
        sa.Column('id', sa.String(64), primary_key=True),
        sa.Column('mailbox', sa.String(255), nullable=False),
        sa.Column('message_id', sa.String(255), nullable=False),
        sa.Column('part_id', sa.String(255), nullable=False),
        sa.Column('sender', sa.String(500), nullable=False),
        sa.Column('subject', sa.Text(), nullable=False),
        sa.Column('filename', sa.String(500), nullable=False),
        sa.Column('s3_key', sa.String(1000), nullable=False),
        sa.Column('cv_id', sa.Uuid(), nullable=False),
        sa.Column('cv_file_id', sa.Uuid(), nullable=False),
        sa.Column('imported_at', sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('gmail_cv_imports')
