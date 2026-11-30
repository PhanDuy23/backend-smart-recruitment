"""merge_heads

Revision ID: 71e2f2510969
Revises: ab614fa3c102, g01b3e72dc40
Create Date: 2026-11-30 09:30:50.616718

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '71e2f2510969'
down_revision: Union[str, Sequence[str], None] = ('ab614fa3c102', 'g01b3e72dc40')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
