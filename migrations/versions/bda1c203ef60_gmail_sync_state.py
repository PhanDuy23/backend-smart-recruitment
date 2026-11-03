"""Durable checkpoints for automatic Gmail synchronization."""

import sqlalchemy as sa
from alembic import op

revision = 'bda1c203ef60'
down_revision = 'bc09ea68fd49'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'gmail_sync_states',
        sa.Column('id', sa.String(20), primary_key=True),
        sa.Column('mailbox', sa.String(255), nullable=False),
        sa.Column('history_id', sa.String(255)),
        sa.Column('bootstrap_history_id', sa.String(255)),
        sa.Column('bootstrap_page_token', sa.Text()),
        sa.Column('history_page_token', sa.Text()),
        sa.Column('pending_batch', sa.Text()),
        sa.Column('last_checked_at', sa.DateTime(timezone=True)),
        sa.Column('last_success_at', sa.DateTime(timezone=True)),
        sa.Column('next_poll_at', sa.DateTime(timezone=True)),
        sa.Column('last_error', sa.Text()),
        sa.Column(
            'consecutive_failures', sa.Integer(), nullable=False, server_default='0'
        ),
    )


def downgrade():
    op.drop_table('gmail_sync_states')
