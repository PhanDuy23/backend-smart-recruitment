"""Allow durable drafts and cancelling unclaimed outgoing mail."""

import sqlalchemy as sa
from alembic import op

revision = 'b29e4c71a063'
down_revision = 'a17de9c526b8'
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    status_checks = [
        constraint
        for constraint in inspector.get_check_constraints('candidate_emails')
        if 'status' in (constraint.get('sqltext') or '').lower()
    ]
    for constraint in status_checks:
        op.drop_constraint(
            op.f(constraint['name']), 'candidate_emails', type_='check'
        )
    op.create_check_constraint(
        op.f('ck_candidate_emails_status'),
        'candidate_emails',
        "status IN ('DRAFT','QUEUED','SENDING','SENT','FAILED','UNKNOWN','CANCELLED')",
    )
    candidate_columns = {
        column['name'] for column in inspector.get_columns('candidate_emails')
    }
    if 'revision' not in candidate_columns:
        op.add_column(
            'candidate_emails',
            sa.Column('revision', sa.Integer(), nullable=False, server_default='1'),
        )

    unique_constraints = {
        constraint['name']
        for constraint in inspector.get_unique_constraints('candidate_emails')
    }
    if 'uq_candidate_emails_cv_kind' in unique_constraints:
        op.drop_constraint(
            'uq_candidate_emails_cv_kind', 'candidate_emails', type_='unique'
        )
    else:
        indexes = {
            index['name'] for index in inspector.get_indexes('candidate_emails')
        }
        if 'uq_candidate_emails_cv_kind' in indexes:
            op.drop_index(
                'uq_candidate_emails_cv_kind', table_name='candidate_emails'
            )
    op.create_index(
        'uq_candidate_emails_cv_kind',
        'candidate_emails',
        ['cv_id', 'kind'],
        unique=True,
        postgresql_where=sa.text("status != 'CANCELLED'"),
    )


def downgrade() -> None:
    if (
        op.get_bind()
        .execute(
            sa.text(
                "SELECT 1 FROM candidate_emails WHERE status IN ('DRAFT','CANCELLED') LIMIT 1"
            )
        )
        .first()
    ):
        message = 'Cannot downgrade while drafts or cancelled emails exist.'
        raise RuntimeError(message)
    op.drop_index('uq_candidate_emails_cv_kind', table_name='candidate_emails')
    op.create_unique_constraint(
        'uq_candidate_emails_cv_kind', 'candidate_emails', ['cv_id', 'kind']
    )
    op.drop_column('candidate_emails', 'revision')
    op.drop_constraint(
        op.f('ck_candidate_emails_status'),
        'candidate_emails',
        type_='check',
    )
    op.create_check_constraint(
        op.f('ck_candidate_emails_status'),
        'candidate_emails',
        "status IN ('QUEUED','SENDING','SENT','FAILED','UNKNOWN')",
    )
