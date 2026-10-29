"""Add recruitment intake codes and Gmail review queue metadata."""

import sqlalchemy as sa
from alembic import op

revision = 'cd54fb13a894'
down_revision = 'bc43ea02f783'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'recruitment_sessions', sa.Column('intake_code', sa.String(40), nullable=True)
    )
    op.create_unique_constraint(
        'uq_recruitment_sessions_intake_code', 'recruitment_sessions', ['intake_code']
    )
    op.create_check_constraint(
        'ck_recruitment_sessions_intake_code',
        'recruitment_sessions',
        "intake_code IS NULL OR intake_code ~ '^[a-z0-9][a-z0-9_-]{0,39}$'",
    )
    op.add_column(
        'gmail_cv_imports',
        sa.Column('recruitment_session_id', sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        'fk_gmail_cv_imports_session',
        'gmail_cv_imports',
        'recruitment_sessions',
        ['recruitment_session_id'],
        ['id'],
        ondelete='RESTRICT',
    )
    op.add_column(
        'gmail_cv_imports',
        sa.Column(
            'recipient_addresses', sa.Text(), server_default='[]', nullable=False
        ),
    )
    op.add_column(
        'gmail_cv_imports',
        sa.Column(
            'intake_status',
            sa.String(30),
            server_default='UNCLASSIFIED',
            nullable=False,
        ),
    )
    op.add_column(
        'gmail_cv_imports',
        sa.Column(
            'routing_reason', sa.String(60), server_default='NOT_ROUTED', nullable=False
        ),
    )
    op.create_check_constraint(
        'ck_gmail_cv_imports_intake_status',
        'gmail_cv_imports',
        "intake_status IN ('UNCLASSIFIED','UNASSIGNED','PENDING_REVIEW','ACCEPTED','INVALID')",
    )
    op.create_index(
        'ix_gmail_cv_imports_intake_queue',
        'gmail_cv_imports',
        ['intake_status', 'recruitment_session_id'],
    )


def downgrade():
    op.drop_index('ix_gmail_cv_imports_intake_queue', table_name='gmail_cv_imports')
    op.drop_constraint(
        'ck_gmail_cv_imports_intake_status', 'gmail_cv_imports', type_='check'
    )
    for column in ('routing_reason', 'intake_status', 'recipient_addresses'):
        op.drop_column('gmail_cv_imports', column)
    op.drop_constraint(
        'fk_gmail_cv_imports_session', 'gmail_cv_imports', type_='foreignkey'
    )
    op.drop_column('gmail_cv_imports', 'recruitment_session_id')
    op.drop_constraint(
        'ck_recruitment_sessions_intake_code', 'recruitment_sessions', type_='check'
    )
    op.drop_constraint(
        'uq_recruitment_sessions_intake_code', 'recruitment_sessions', type_='unique'
    )
    op.drop_column('recruitment_sessions', 'intake_code')
