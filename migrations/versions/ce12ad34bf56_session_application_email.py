"""Store each recruitment session's application email.

Revision ID: ce12ad34bf56
Revises: bda1c203ef60
"""

from alembic import op
import sqlalchemy as sa

revision = 'ce12ad34bf56'
down_revision = 'bda1c203ef60'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'recruitment_sessions',
        sa.Column('application_email', sa.String(255), nullable=True),
    )
    op.create_unique_constraint(
        'uq_recruitment_sessions_application_email',
        'recruitment_sessions',
        ['application_email'],
    )


def downgrade():
    op.drop_constraint(
        'uq_recruitment_sessions_application_email',
        'recruitment_sessions',
        type_='unique',
    )
    op.drop_column('recruitment_sessions', 'application_email')
