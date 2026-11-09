"""CV screening decisions and candidate email outbox."""

from alembic import op
import sqlalchemy as sa

revision = 'd02ca45ef678'
down_revision = 'ce12ad34bf56'
branch_labels = None
depends_on = None


def upgrade():
    columns = {
        c['name'] for c in sa.inspect(op.get_bind()).get_columns('gmail_cv_imports')
    }
    fields = [
        sa.Column(
            'screening_result', sa.String(20), nullable=False, server_default='PENDING'
        ),
        sa.Column('screening_note', sa.Text(), nullable=True),
        sa.Column(
            'screened_by',
            sa.Uuid(),
            sa.ForeignKey('users.id', ondelete='RESTRICT'),
            nullable=True,
        ),
        sa.Column('screened_at', sa.DateTime(timezone=True), nullable=True),
    ]
    for column in fields:
        if column.name not in columns:
            op.add_column('gmail_cv_imports', column)
    constraints = {
        c['name']
        for c in sa.inspect(op.get_bind()).get_check_constraints('gmail_cv_imports')
    }
    if 'ck_gmail_cv_imports_screening_result' not in constraints:
        op.create_check_constraint(
            'ck_gmail_cv_imports_screening_result',
            'gmail_cv_imports',
            "screening_result IN ('PENDING','PASSED','REJECTED')",
        )
    if sa.inspect(op.get_bind()).has_table('candidate_emails'):
        return
    op.create_table(
        'candidate_emails',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column(
            'import_id',
            sa.String(64),
            sa.ForeignKey('gmail_cv_imports.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column(
            'session_id',
            sa.Uuid(),
            sa.ForeignKey('recruitment_sessions.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column('kind', sa.String(40), nullable=False),
        sa.Column('idempotency_key', sa.Uuid(), nullable=False, unique=True),
        sa.Column('mailbox', sa.String(255), nullable=False),
        sa.Column('recipient', sa.String(255), nullable=False),
        sa.Column('subject', sa.String(200), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column(
            'requested_by',
            sa.Uuid(),
            sa.ForeignKey('users.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column('status', sa.String(20), nullable=False, server_default='QUEUED'),
        sa.Column('attempts', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('rfc_message_id', sa.String(255), nullable=False, unique=True),
        sa.Column('gmail_message_id', sa.String(255)),
        sa.Column('gmail_thread_id', sa.String(255)),
        sa.Column('last_error', sa.Text()),
        sa.Column('started_at', sa.DateTime(timezone=True)),
        sa.Column('sent_at', sa.DateTime(timezone=True)),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            'import_id', 'kind', name='uq_candidate_emails_import_kind'
        ),
        sa.CheckConstraint(
            "status IN ('QUEUED','SENDING','SENT','FAILED','UNKNOWN')",
            name='ck_candidate_emails_status',
        ),
    )
    op.create_index('ix_candidate_emails_import_id', 'candidate_emails', ['import_id'])
    op.create_index('ix_candidate_emails_status', 'candidate_emails', ['status'])


def downgrade():
    if (
        op.get_bind()
        .execute(
            sa.text(
                "SELECT count(*) FROM gmail_cv_imports WHERE screening_result <> 'PENDING' OR screened_at IS NOT NULL"
            )
        )
        .scalar_one()
    ):
        raise RuntimeError(
            'Screening decisions contain audit data; export before downgrade.'
        )
    if (
        op.get_bind()
        .execute(sa.text('SELECT count(*) FROM candidate_emails'))
        .scalar_one()
    ):
        raise RuntimeError(
            'Candidate emails contain audit data; export before downgrade.'
        )
    op.drop_table('candidate_emails')
    op.drop_constraint(
        'ck_gmail_cv_imports_screening_result', 'gmail_cv_imports', type_='check'
    )
    for column in ('screened_at', 'screened_by', 'screening_note', 'screening_result'):
        op.drop_column('gmail_cv_imports', column)
