"""Create job descriptions and recruitment sessions."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = 'bc43ea02f783'
down_revision = 'ab32d901e672'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'job_descriptions',
        sa.Column(
            'id',
            sa.Uuid(),
            server_default=sa.text('gen_random_uuid()'),
            primary_key=True,
        ),
        sa.Column('role', sa.String(255), nullable=False),
        sa.Column('level', sa.String(50), nullable=False),
        sa.Column('skills', postgresql.JSONB(), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('required_experience', sa.Text(), nullable=False),
        sa.Column('status', sa.String(30), server_default='PENDING', nullable=True),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('created_by', sa.Uuid(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ['created_by'],
            ['users.id'],
            name='fk_job_descriptions_created_by_users',
            ondelete='RESTRICT',
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name='ck_job_descriptions_jd_status',
        ),
        sa.CheckConstraint(
            "jsonb_typeof(skills) = 'array'", name='ck_job_descriptions_jd_skills_array'
        ),
    )
    op.create_index(
        'ix_job_descriptions_created_by', 'job_descriptions', ['created_by']
    )
    op.create_table(
        'recruitment_sessions',
        sa.Column(
            'id',
            sa.Uuid(),
            server_default=sa.text('gen_random_uuid()'),
            primary_key=True,
        ),
        sa.Column('jd_id', sa.Uuid(), nullable=False),
        sa.Column('hiring_manager_id', sa.Uuid(), nullable=False),
        sa.Column('department_id', sa.Uuid(), nullable=True),
        sa.Column('assigned_hr_id', sa.Uuid(), nullable=True),
        sa.Column('sla_due_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('application_deadline', sa.DateTime(timezone=True), nullable=True),
        sa.Column('status', sa.String(10), server_default='OPEN', nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ['jd_id'],
            ['job_descriptions.id'],
            name='fk_recruitment_sessions_jd_id_job_descriptions',
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['hiring_manager_id'],
            ['users.id'],
            name='fk_recruitment_sessions_hiring_manager_id_users',
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['assigned_hr_id'],
            ['users.id'],
            name='fk_recruitment_sessions_assigned_hr_id_users',
            ondelete='SET NULL',
        ),
        sa.CheckConstraint(
            "status IN ('OPEN', 'CLOSED')",
            name='ck_recruitment_sessions_session_status',
        ),
    )
    for column in ('jd_id', 'hiring_manager_id', 'assigned_hr_id'):
        op.create_index(
            f'ix_recruitment_sessions_{column}', 'recruitment_sessions', [column]
        )


def downgrade() -> None:
    op.drop_table('recruitment_sessions')
    op.drop_table('job_descriptions')
