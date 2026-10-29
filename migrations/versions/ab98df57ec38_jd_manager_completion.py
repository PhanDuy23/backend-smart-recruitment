"""Add HM handoff status for HR Manager completion."""

from alembic import op
import sqlalchemy as sa

revision = 'ab98df57ec38'
down_revision = 'fa87ce46db27'
branch_labels = None
depends_on = None
NAME = 'ck_job_descriptions_jd_status'


def upgrade():
    op.drop_constraint(NAME, 'job_descriptions', type_='check')
    op.create_check_constraint(
        NAME,
        'job_descriptions',
        "status IN ('DRAFT','PENDING_COMPLETION','PENDING_HR','PENDING','APPROVED','REJECTED','REQUESTED_CHANGES')",
    )


def downgrade():
    if (
        op.get_bind()
        .execute(
            sa.text(
                "SELECT count(*) FROM job_descriptions WHERE status='PENDING_COMPLETION'"
            )
        )
        .scalar_one()
    ):
        raise RuntimeError('Resolve PENDING_COMPLETION records before downgrade.')
    op.drop_constraint(NAME, 'job_descriptions', type_='check')
    op.create_check_constraint(
        NAME,
        'job_descriptions',
        "status IN ('DRAFT','PENDING_HR','PENDING','APPROVED','REJECTED','REQUESTED_CHANGES')",
    )
