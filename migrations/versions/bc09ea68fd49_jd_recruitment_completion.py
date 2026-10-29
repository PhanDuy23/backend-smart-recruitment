"""Add HR Manager recruitment contact fields and completion tracking."""

import sqlalchemy as sa
from alembic import op

revision = 'bc09ea68fd49'
down_revision = 'ab98df57ec38'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'job_descriptions', sa.Column('contact_email', sa.String(255), nullable=True)
    )
    op.add_column(
        'job_descriptions', sa.Column('contact_phone', sa.String(30), nullable=True)
    )
    op.add_column(
        'job_descriptions',
        sa.Column('application_instructions', sa.Text(), nullable=True),
    )
    op.drop_constraint(
        'ck_job_descriptions_jd_status', 'job_descriptions', type_='check'
    )
    op.create_check_constraint(
        'ck_job_descriptions_jd_status',
        'job_descriptions',
        "status IN ('DRAFT','PENDING_COMPLETION','COMPLETED','PENDING_HR','PENDING','APPROVED','REJECTED','REQUESTED_CHANGES')",
    )
    op.drop_constraint(
        'ck_jd_approval_events_approval_action', 'jd_approval_events', type_='check'
    )
    op.create_check_constraint(
        'ck_jd_approval_events_approval_action',
        'jd_approval_events',
        "action IN ('SUBMITTED','RECRUITMENT_INFO_UPDATED','COMPLETED','APPROVED','REJECTED','REQUESTED_CHANGES')",
    )


def downgrade():
    connection = op.get_bind()
    if (
        connection.execute(
            sa.text("SELECT count(*) FROM job_descriptions WHERE status='COMPLETED'")
        ).scalar_one()
        or connection.execute(
            sa.text(
                "SELECT count(*) FROM jd_approval_events WHERE action IN ('RECRUITMENT_INFO_UPDATED','COMPLETED')"
            )
        ).scalar_one()
    ):
        raise RuntimeError(
            'Resolve completion records before downgrade; history must not be silently deleted.'
        )
    op.drop_constraint(
        'ck_jd_approval_events_approval_action', 'jd_approval_events', type_='check'
    )
    op.create_check_constraint(
        'ck_jd_approval_events_approval_action',
        'jd_approval_events',
        "action IN ('SUBMITTED','APPROVED','REJECTED','REQUESTED_CHANGES')",
    )
    op.drop_constraint(
        'ck_job_descriptions_jd_status', 'job_descriptions', type_='check'
    )
    op.create_check_constraint(
        'ck_job_descriptions_jd_status',
        'job_descriptions',
        "status IN ('DRAFT','PENDING_COMPLETION','PENDING_HR','PENDING','APPROVED','REJECTED','REQUESTED_CHANGES')",
    )
    for name in ('application_instructions', 'contact_phone', 'contact_email'):
        op.drop_column('job_descriptions', name)
