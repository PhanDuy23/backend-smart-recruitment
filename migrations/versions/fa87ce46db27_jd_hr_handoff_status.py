"""Distinguish HM handoff to HR from HR Manager approval queue."""

from alembic import op
import sqlalchemy as sa

revision = 'fa87ce46db27'
down_revision = 'ef76bd35ca16'
branch_labels = None
depends_on = None
CONSTRAINT = 'ck_job_descriptions_jd_status'


def upgrade():
    op.drop_constraint(CONSTRAINT, 'job_descriptions', type_='check')
    op.create_check_constraint(
        CONSTRAINT,
        'job_descriptions',
        "status IN ('DRAFT','PENDING_HR','PENDING','APPROVED','REJECTED','REQUESTED_CHANGES')",
    )


def downgrade():
    # Do not silently move a JD to the wrong approval queue.
    pending = (
        op.get_bind()
        .execute(
            sa.text("SELECT count(*) FROM job_descriptions WHERE status='PENDING_HR'")
        )
        .scalar_one()
    )
    if pending:
        raise RuntimeError('Resolve PENDING_HR JDs before downgrading this migration.')
    op.drop_constraint(CONSTRAINT, 'job_descriptions', type_='check')
    op.create_check_constraint(
        CONSTRAINT,
        'job_descriptions',
        "status IN ('DRAFT','PENDING','APPROVED','REJECTED','REQUESTED_CHANGES')",
    )
