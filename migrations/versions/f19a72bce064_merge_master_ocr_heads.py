"""Join master CV/session migrations with OCR review metadata.

No tables, columns or data changes; both parent branches must be applied.
"""

revision = 'f19a72bce064'
down_revision = ('c7e4a91b2d03', 'e13db56fa789')
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
