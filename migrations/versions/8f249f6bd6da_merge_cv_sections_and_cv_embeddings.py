"""merge cv sections and cv embeddings

Revision ID: 8f249f6bd6da
Revises: 7be42c6a109d, 7963bb9c721b
Create Date: 2026-10-11 20:37:41.365188

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8f249f6bd6da'
down_revision: Union[str, Sequence[str], None] = ('7be42c6a109d', '7963bb9c721b')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
