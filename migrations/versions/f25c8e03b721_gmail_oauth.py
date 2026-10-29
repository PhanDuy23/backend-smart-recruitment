"""Persist one-time Gmail OAuth states and encrypted mailbox credentials."""

from alembic import op
import sqlalchemy as sa

revision = 'f25c8e03b721'
down_revision = 'e14b7d92a610'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'gmail_oauth_states',
        sa.Column('state_hash', sa.String(64), primary_key=True),
        sa.Column('browser_hash', sa.String(64), nullable=False),
        sa.Column('admin_id', sa.Uuid(), nullable=False),
        sa.Column('verifier_encrypted', sa.Text(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        'gmail_connections',
        sa.Column('id', sa.String(20), primary_key=True),
        sa.Column('mailbox', sa.String(255), nullable=False),
        sa.Column('client_id', sa.String(255), nullable=False),
        sa.Column('access_encrypted', sa.Text(), nullable=False),
        sa.Column('refresh_encrypted', sa.Text(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('connected_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('connected_by', sa.Uuid(), nullable=False),
        sa.Column('requires_reconnect', sa.Boolean(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('gmail_connections')
    op.drop_table('gmail_oauth_states')
