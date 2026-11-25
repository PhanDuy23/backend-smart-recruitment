"""Create the legacy users table when bootstrapping an empty database.

Revision ID: 000000000001
Revises:
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '000000000001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if sa.inspect(bind).has_table('users'):
        return

    # The shared PostgreSQL gender enum also serves CV candidates (which add OTHER).
    gender = sa.Enum('MALE', 'FEMALE', 'OTHER', name='gender')
    role = sa.Enum('USER', 'ADMIN', name='role')

    op.create_table(
        'users',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('username', sa.String(length=15), nullable=False),
        sa.Column('fullname', sa.String(length=50), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('password', sa.String(length=255), nullable=False),
        sa.Column('gender', gender, nullable=False),
        sa.Column('role', role, nullable=False),
        sa.Column(
            'must_change_password',
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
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
        sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    )


def downgrade() -> None:
    bind = op.get_bind()
    if not sa.inspect(bind).has_table('users'):
        return
    op.drop_table('users')
    if bind.dialect.name == 'postgresql':
        sa.Enum(name='role').drop(bind, checkfirst=True)
        sa.Enum(name='gender').drop(bind, checkfirst=True)
