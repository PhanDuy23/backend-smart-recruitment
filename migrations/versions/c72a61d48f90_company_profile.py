"""Add shared company profile and demo company.

Revision ID: c72a61d48f90
Revises: ebea19f16b69
"""

from datetime import date
from uuid import UUID

import sqlalchemy as sa
from alembic import op

revision = 'c72a61d48f90'
down_revision = 'ebea19f16b69'
branch_labels = None
depends_on = None


def upgrade() -> None:
    table = op.create_table(
        'company_profile',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('website', sa.String(500)),
        sa.Column('address', sa.Text()),
        sa.Column('phone', sa.String(30)),
        sa.Column('email', sa.String(255)),
        sa.Column('established_date', sa.Date()),
        sa.Column('description', sa.Text()),
        sa.Column('logo_url', sa.Text()),
        sa.Column('email_signature', sa.Text()),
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
    )
    op.bulk_insert(
        table,
        [
            {
                'id': UUID('70731066-3b31-4dcb-a1a4-fde68ad1f127'),
                'name': 'Công ty TNHH Công nghệ TalentBridge',
                'website': 'https://talentbridge.example',
                'address': 'Tầng 5, Tòa nhà TalentBridge, 128 Đường Công Nghệ, phường Cầu Giấy, Hà Nội',
                'phone': '024 0000 0123',
                'email': 'hoanghaothien000@gmail.com',
                'established_date': date(2020, 6, 15),
                'description': 'TalentBridge phát triển phần mềm và giải pháp công nghệ hỗ trợ doanh nghiệp quản lý nhân sự, tuyển dụng và chuyển đổi số.',
                'logo_url': None,
                'email_signature': 'Bộ phận Tuyển dụng | TalentBridge\nTầng 5, Tòa nhà TalentBridge, 128 Đường Công Nghệ, Hà Nội\nĐiện thoại: 024 0000 0123\nEmail: hoanghaothien000@gmail.com\nWebsite: talentbridge.example',
            }
        ],
    )


def downgrade() -> None:
    op.drop_table('company_profile')
