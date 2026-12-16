"""JD skill_or_groups JSONB for OR-style skill requirements."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'p09_jd_skill_or_groups'
down_revision = 'p08_ranking_eval_labels'
branch_labels = None
depends_on = None

_TABLE = 'job_descriptions'


def upgrade() -> None:
    op.add_column(
        _TABLE,
        sa.Column(
            'skill_or_groups',
            postgresql.JSONB(astext_type=sa.Text()),
            server_default='[]',
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column(_TABLE, 'skill_or_groups')