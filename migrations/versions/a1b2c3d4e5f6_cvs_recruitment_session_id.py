"""cvs.recruitment_session_id FK to recruitment_sessions

Revision ID: a1b2c3d4e5f6
Revises: f8a2c91d4e03
"""

from alembic import op
import sqlalchemy as sa


revision = 'a1b2c3d4e5f6'
down_revision = 'f8a2c91d4e03'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'cvs',
        sa.Column('recruitment_session_id', sa.Uuid(), nullable=True),
    )
    # Backfill from gmail intake (same CV id) where session is known
    op.execute(
        """
        UPDATE cvs AS c
        SET recruitment_session_id = g.recruitment_session_id
        FROM gmail_cv_imports AS g
        WHERE c.id = g.cv_id
          AND c.recruitment_session_id IS NULL
          AND g.recruitment_session_id IS NOT NULL
        """
    )
    conn = op.get_bind()
    remaining = conn.execute(
        sa.text('SELECT count(*) FROM cvs WHERE recruitment_session_id IS NULL')
    ).scalar_one()
    if remaining and int(remaining) > 0:
        raise RuntimeError(
            f'Cannot set NOT NULL on cvs.recruitment_session_id: {remaining} row(s) '
            'still NULL after backfill from gmail_cv_imports. Assign sessions or delete orphans, then re-run.'
        )

    op.alter_column(
        'cvs',
        'recruitment_session_id',
        existing_type=sa.Uuid(),
        nullable=False,
    )
    op.create_index(
        op.f('ix_cvs_recruitment_session_id'),
        'cvs',
        ['recruitment_session_id'],
        unique=False,
    )
    op.create_foreign_key(
        op.f('fk_cvs_recruitment_session_id_recruitment_sessions'),
        'cvs',
        'recruitment_sessions',
        ['recruitment_session_id'],
        ['id'],
        ondelete='RESTRICT',
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f('fk_cvs_recruitment_session_id_recruitment_sessions'),
        'cvs',
        type_='foreignkey',
    )
    op.drop_index(op.f('ix_cvs_recruitment_session_id'), table_name='cvs')
    op.drop_column('cvs', 'recruitment_session_id')
