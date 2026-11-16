"""Allow invitation emails for uploaded CVs as well as Gmail CVs."""

import sqlalchemy as sa
from alembic import op

revision = 'f63b092d81a4'
down_revision = 'c72a61d48f90'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        'candidate_emails', 'import_id', existing_type=sa.String(), nullable=True
    )
    op.add_column('candidate_emails', sa.Column('cv_id', sa.Uuid(), nullable=True))
    op.create_foreign_key(
        'fk_candidate_emails_cv_id_cvs',
        'candidate_emails',
        'cvs',
        ['cv_id'],
        ['id'],
        ondelete='RESTRICT',
    )
    op.create_index('ix_candidate_emails_cv_id', 'candidate_emails', ['cv_id'])
    op.create_unique_constraint(
        'uq_candidate_emails_cv_kind', 'candidate_emails', ['cv_id', 'kind']
    )


def downgrade() -> None:
    # Refuse a lossy downgrade if upload-origin emails already exist.
    if (
        op.get_bind()
        .execute(
            sa.text('SELECT 1 FROM candidate_emails WHERE import_id IS NULL LIMIT 1')
        )
        .first()
    ):
        message = 'Cannot downgrade while upload-origin emails exist.'
        raise RuntimeError(message)
    op.drop_constraint(
        'uq_candidate_emails_cv_kind', 'candidate_emails', type_='unique'
    )
    op.drop_index('ix_candidate_emails_cv_id', table_name='candidate_emails')
    op.drop_constraint(
        'fk_candidate_emails_cv_id_cvs', 'candidate_emails', type_='foreignkey'
    )
    op.drop_column('candidate_emails', 'cv_id')
    op.alter_column(
        'candidate_emails', 'import_id', existing_type=sa.String(), nullable=False
    )
