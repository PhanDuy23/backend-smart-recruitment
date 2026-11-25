"""Recipient-scoped internal notifications."""
# ruff: noqa: INP001

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = 'ab614fa3c102'
down_revision = ('f19a72bce064', 'b29e4c71a063')
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'notifications',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column(
            'recipient_id',
            sa.Uuid(),
            sa.ForeignKey('users.id', ondelete='CASCADE'),
            nullable=False,
        ),
        sa.Column(
            'actor_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL')
        ),
        sa.Column('event_id', sa.Uuid(), nullable=False),
        sa.Column('event_type', sa.String(80), nullable=False),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('resource_type', sa.String(40), nullable=False),
        sa.Column('resource_id', sa.Uuid(), nullable=False),
        sa.Column('metadata', postgresql.JSONB(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column('read_at', sa.DateTime(timezone=True)),
        sa.UniqueConstraint(
            'event_id', 'recipient_id', name='uq_notifications_event_recipient'
        ),
    )
    op.create_index(
        'ix_notifications_recipient_created',
        'notifications',
        ['recipient_id', sa.text('created_at DESC'), sa.text('id DESC')],
    )
    op.create_index(
        'ix_notifications_unread',
        'notifications',
        ['recipient_id'],
        postgresql_where=sa.text('read_at IS NULL'),
    )


def downgrade() -> None:
    op.drop_table('notifications')
