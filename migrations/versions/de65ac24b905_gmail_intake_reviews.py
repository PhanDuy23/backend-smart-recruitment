"""Persist intake assignment and review history."""

import sqlalchemy as sa
from alembic import op

revision = 'de65ac24b905'
down_revision = 'cd54fb13a894'
branch_labels = None
depends_on = None


def upgrade():
    op.create_index('ix_gmail_cv_imports_cv_id', 'gmail_cv_imports', ['cv_id'])
    op.create_table(
        'gmail_intake_events',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column(
            'import_id',
            sa.String(64),
            sa.ForeignKey('gmail_cv_imports.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column(
            'actor_id',
            sa.Uuid(),
            sa.ForeignKey('users.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column('action', sa.String(30), nullable=False),
        sa.Column('reason', sa.Text(), nullable=False),
        sa.Column(
            'session_id',
            sa.Uuid(),
            sa.ForeignKey('recruitment_sessions.id', ondelete='RESTRICT'),
            nullable=True,
        ),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        'ix_gmail_intake_events_import_id', 'gmail_intake_events', ['import_id']
    )


def downgrade():
    op.drop_index('ix_gmail_cv_imports_cv_id', table_name='gmail_cv_imports')
    op.drop_table('gmail_intake_events')
