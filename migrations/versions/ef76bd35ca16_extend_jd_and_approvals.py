"""Extend JD content, recruitment conditions and approval history."""

import sqlalchemy as sa
from alembic import op

revision = 'ef76bd35ca16'
down_revision = 'de65ac24b905'
branch_labels = None
depends_on = None


def upgrade():
    for name, kind in [
        ('benefits', sa.Text()),
        ('employment_type', sa.String(30)),
        ('work_location', sa.Text()),
        ('work_mode', sa.String(20)),
        ('min_experience_months', sa.Integer()),
    ]:
        op.add_column('job_descriptions', sa.Column(name, kind, nullable=True))
    op.execute("UPDATE job_descriptions SET status = 'DRAFT' WHERE status IS NULL")
    op.drop_constraint(
        'ck_job_descriptions_jd_status', 'job_descriptions', type_='check'
    )
    op.alter_column(
        'job_descriptions',
        'status',
        existing_type=sa.String(30),
        nullable=False,
        server_default='DRAFT',
    )
    op.create_check_constraint(
        'ck_job_descriptions_jd_status',
        'job_descriptions',
        "status IN ('DRAFT','PENDING','APPROVED','REJECTED','REQUESTED_CHANGES')",
    )
    op.create_check_constraint(
        'ck_job_descriptions_jd_experience',
        'job_descriptions',
        'min_experience_months IS NULL OR min_experience_months >= 0',
    )
    op.create_check_constraint(
        'ck_job_descriptions_jd_work_mode',
        'job_descriptions',
        "work_mode IS NULL OR work_mode IN ('ONSITE','HYBRID','REMOTE')",
    )
    op.create_check_constraint(
        'ck_job_descriptions_jd_employment_type',
        'job_descriptions',
        "employment_type IS NULL OR employment_type IN ('FULL_TIME','PART_TIME','INTERNSHIP','CONTRACT','FREELANCE')",
    )
    op.add_column(
        'recruitment_sessions',
        sa.Column('headcount', sa.Integer(), server_default='1', nullable=False),
    )
    for name in ('salary_min', 'salary_max'):
        op.add_column(
            'recruitment_sessions', sa.Column(name, sa.Numeric(18, 2), nullable=True)
        )
    op.add_column(
        'recruitment_sessions', sa.Column('currency', sa.String(3), nullable=True)
    )
    op.create_check_constraint(
        'ck_recruitment_sessions_session_headcount',
        'recruitment_sessions',
        'headcount > 0',
    )
    op.create_check_constraint(
        'ck_recruitment_sessions_session_salary',
        'recruitment_sessions',
        '(salary_min IS NULL OR salary_min >= 0) AND (salary_max IS NULL OR salary_max >= 0) AND (salary_min IS NULL OR salary_max IS NULL OR salary_max >= salary_min)',
    )
    op.create_check_constraint(
        'ck_recruitment_sessions_session_currency',
        'recruitment_sessions',
        '(currency IS NULL OR (length(currency) = 3 AND currency = upper(currency))) AND ((salary_min IS NULL AND salary_max IS NULL) OR currency IS NOT NULL)',
    )
    op.create_table(
        'jd_approval_events',
        sa.Column(
            'id',
            sa.Uuid(),
            server_default=sa.text('gen_random_uuid()'),
            primary_key=True,
        ),
        sa.Column(
            'jd_id',
            sa.Uuid(),
            sa.ForeignKey('job_descriptions.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column(
            'actor_id',
            sa.Uuid(),
            sa.ForeignKey('users.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column('action', sa.String(30), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "action IN ('SUBMITTED','APPROVED','REJECTED','REQUESTED_CHANGES')",
            name='ck_jd_approval_events_approval_action',
        ),
    )
    op.create_index('ix_jd_approval_events_jd_id', 'jd_approval_events', ['jd_id'])
    op.create_index(
        'ix_jd_approval_events_actor_id', 'jd_approval_events', ['actor_id']
    )


def downgrade():
    op.drop_table('jd_approval_events')
    for name in ('session_currency', 'session_salary', 'session_headcount'):
        op.drop_constraint(
            'ck_recruitment_sessions_' + name, 'recruitment_sessions', type_='check'
        )
    for name in ('currency', 'salary_max', 'salary_min', 'headcount'):
        op.drop_column('recruitment_sessions', name)
    for name in ('jd_employment_type', 'jd_work_mode', 'jd_experience', 'jd_status'):
        op.drop_constraint(
            'ck_job_descriptions_' + name, 'job_descriptions', type_='check'
        )
    op.execute(
        "UPDATE job_descriptions SET status = 'PENDING' WHERE status IN ('DRAFT','REQUESTED_CHANGES')"
    )
    op.alter_column(
        'job_descriptions',
        'status',
        existing_type=sa.String(30),
        nullable=True,
        server_default='PENDING',
    )
    op.create_check_constraint(
        'ck_job_descriptions_jd_status',
        'job_descriptions',
        "status IN ('PENDING','APPROVED','REJECTED')",
    )
    for name in (
        'min_experience_months',
        'work_mode',
        'work_location',
        'employment_type',
        'benefits',
    ):
        op.drop_column('job_descriptions', name)
