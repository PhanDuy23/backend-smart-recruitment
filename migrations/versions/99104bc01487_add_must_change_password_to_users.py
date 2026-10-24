"""add_must_change_password_to_users

Revision ID: 99104bc01487
Revises: e14b7d92a610
Create Date: 2026-10-24 13:45:49.499576

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '99104bc01487'
down_revision: Union[str, Sequence[str], None] = 'e14b7d92a610'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'users',
        sa.Column('must_change_password', sa.Boolean(), nullable=False, server_default='false'),
    )


def downgrade() -> None:
    op.drop_column('users', 'must_change_password')
