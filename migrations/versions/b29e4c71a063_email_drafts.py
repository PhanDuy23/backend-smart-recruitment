"""Allow durable drafts and cancelling unclaimed outgoing mail."""

import sqlalchemy as sa
from alembic import op

revision = 'b29e4c71a063'
down_revision = 'a17de9c526b8'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(
        op.f('ck_candidate_emails_status'),
        'candidate_emails',
        type_='check',
    )
    op.create_check_constraint(
        op.f('ck_candidate_emails_status'),
        'candidate_emails',
        "status IN ('DRAFT','QUEUED','SENDING','SENT','FAILED','UNKNOWN','CANCELLED')",
    )
    op.add_column(
        'candidate_emails',
        sa.Column('revision', sa.Integer(), nullable=False, server_default='1'),
    )
    op.drop_constraint(
        'uq_candidate_emails_cv_kind', 'candidate_emails', type_='unique'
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
