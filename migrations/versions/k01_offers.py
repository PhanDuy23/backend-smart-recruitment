"""Offers module: offers table, cvstatus 'HIRED', hired_count on sessions.

1. Extends the ``cvstatus`` Postgres enum with ``HIRED`` (uppercase, set when
   an offer is accepted). Uses type rename to avoid leaving a stale lowercase
   ``hired`` value from an earlier migration attempt.
2. Adds ``recruitment_sessions.hired_count`` (denormalized counter bumped
   on offer acceptance).
3. Creates the ``offers`` table (one offer per CV) with a composite index
   on (recruitment_session_id, status) for list/metrics queries.

Revision ID: k01_offers
Revises: j01b7c2d9e4f1
"""

import sqlalchemy as sa
from alembic import op

revision = 'k01_offers'
down_revision = 'j01b7c2d9e4f1'
branch_labels = None
depends_on = None

# All known cvstatus values in order (excluding stale lowercase 'hired').
_CVSTATUS_VALUES = (
    'DRAFT',
    'ACTIVE',
    'ARCHIVED',
    'CV_PASSED',
    'CV_FAILED',
    'INTERVIEW_PASSED',
    'INTERVIEW_FAILED',
    'HIRED',
)


def _enum_labels(conn: sa.engine.Connection) -> list[str]:
    result = conn.execute(
        sa.text(
            "SELECT e.enumlabel FROM pg_enum e "
            "JOIN pg_type t ON t.oid = e.enumtypid "
            "WHERE t.typname = 'cvstatus' ORDER BY e.enumsortorder"
        )
    )
    return [row[0] for row in result]


def _rebuild_cvstatus(conn: sa.engine.Connection) -> None:
    """Rename type to drop stale values; recreate with the canonical set."""
    labels = _enum_labels(conn)
    need = set(_CVSTATUS_VALUES)
    has = set(labels)
    stale = has - need  # e.g. lowercase 'hired' from a previous migration run

    if 'HIRED' in has and not stale:
        return  # already clean

    # Postgres cannot remove enum values, so we recreate the type.
    conn.execute(sa.text('ALTER TYPE cvstatus RENAME TO cvstatus_old'))
    values_sql = ', '.join(f"'{v}'" for v in _CVSTATUS_VALUES)
    conn.execute(sa.text(f'CREATE TYPE cvstatus AS ENUM ({values_sql})'))
    conn.execute(
        sa.text(
            'ALTER TABLE cvs ALTER COLUMN status TYPE cvstatus '
            'USING status::text::cvstatus'
        )
    )
    conn.execute(sa.text('DROP TYPE cvstatus_old'))


def upgrade() -> None:
    bind = op.get_bind()

    with op.get_context().autocommit_block():
        labels = _enum_labels(bind)
        if 'HIRED' not in labels:
            op.execute("ALTER TYPE cvstatus ADD VALUE IF NOT EXISTS 'HIRED'")

    # If a stale lowercase 'hired' exists (from a previous partial run),
    # rebuild the enum cleanly inside a transaction.
    bind = op.get_bind()
    labels = _enum_labels(bind)
    if set(labels) != set(_CVSTATUS_VALUES):
        _rebuild_cvstatus(bind)

    inspector = sa.inspect(bind)
    session_columns = {c['name'] for c in inspector.get_columns('recruitment_sessions')}
    if 'hired_count' not in session_columns:
        op.add_column(
            'recruitment_sessions',
            sa.Column('hired_count', sa.Integer(), nullable=False, server_default='0'),
        )

    if inspector.has_table('offers'):
        return
    op.create_table(
        'offers',
        sa.Column(
            'id',
            sa.Uuid(),
            primary_key=True,
            server_default=sa.text('gen_random_uuid()'),
        ),
        sa.Column('cv_id', sa.Uuid(), sa.ForeignKey('cvs.id', ondelete='RESTRICT'), nullable=False),
        sa.Column(
            'candidate_id',
            sa.Uuid(),
            sa.ForeignKey('candidates.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column(
            'recruitment_session_id',
            sa.Uuid(),
            sa.ForeignKey('recruitment_sessions.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column('status', sa.String(30), nullable=False, server_default='PENDING_OFFER'),
        sa.Column('salary_amount', sa.String(100), nullable=True),
        sa.Column('salary_numeric', sa.Numeric(15, 2), nullable=True),
        sa.Column('salary_currency', sa.String(10), nullable=False, server_default='VND'),
        sa.Column('start_date', sa.Date(), nullable=True),
        sa.Column('deadline', sa.Date(), nullable=True),
        sa.Column('work_location', sa.String(255), nullable=True),
        sa.Column('contract_type', sa.String(50), nullable=True),
        sa.Column('probation_period', sa.String(50), nullable=True),
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column('rejection_reason', sa.Text(), nullable=True),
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
        sa.CheckConstraint(
            "status IN ('PENDING_OFFER','OFFER_SET','OFFER_SENT','ACCEPTED','REJECTED','CANCELLED')",
            name='offer_status',
        ),
        sa.CheckConstraint(
            '(salary_numeric IS NULL OR salary_numeric >= 0)',
            name='offer_salary_numeric',
        ),
    )
    op.create_index('uq_offers_cv_id', 'offers', ['cv_id'], unique=True)
    op.create_index('ix_offers_status', 'offers', ['status'])
    op.create_index(
        'idx_offers_session_status',
        'offers',
        ['recruitment_session_id', 'status'],
    )


def downgrade() -> None:
    op.drop_index('idx_offers_session_status', table_name='offers')
    op.drop_index('ix_offers_status', table_name='offers')
    op.drop_index('uq_offers_cv_id', table_name='offers')
    op.drop_table('offers')
    op.drop_column('recruitment_sessions', 'hired_count')
    # 'HIRED' enum value cannot be removed from cvstatus without recreating the type.
    # In production: run a manual type rebuild if needed.
