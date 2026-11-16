"""Add editable email templates with an initial interview invitation."""

from uuid import UUID

import sqlalchemy as sa
from alembic import op

revision = 'a17de9c526b8'
down_revision = 'f63b092d81a4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    table = op.create_table(
        'email_templates',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('name', sa.String(120), nullable=False),
        sa.Column('kind', sa.String(40), nullable=False),
        sa.Column('subject', sa.String(200), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            'is_default', sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column(
            'created_by', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL')
        ),
        sa.Column(
            'updated_by', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL')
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
        sa.CheckConstraint(
            'NOT is_default OR is_active',
            name=op.f('ck_email_templates_email_template_default_active'),
        ),
    )
    op.create_index(
        'uq_email_templates_active_default',
        'email_templates',
        ['kind'],
        unique=True,
        postgresql_where=sa.text('is_default AND is_active'),
    )
    op.bulk_insert(
        table,
        [
            {
                'id': UUID('2e21ee67-aab3-4cf9-af8b-16faeec20d35'),
                'name': 'Thông báo đạt CV và thư mời phỏng vấn',
                'kind': 'INTERVIEW_INVITATION',
                'subject': 'Thư mời phỏng vấn — {{position}} | {{company_name}}',
                'body': 'Chào {{candidate_name}},\n\nCảm ơn bạn đã ứng tuyển vị trí {{position}} tại {{company_name}}. Chúng tôi trân trọng thông báo bạn đã vượt qua vòng hồ sơ và kính mời bạn tham dự phỏng vấn.\n\nThông tin lịch phỏng vấn đã trao đổi:\n{{interview_schedule}}\nHình thức: {{interview_mode}}\nĐịa điểm / Link họp: {{interview_location}}\n\nNếu cần hỗ trợ hoặc thay đổi lịch, vui lòng phản hồi email này.\n\nTrân trọng,\n{{hr_name}}\nEmail HR: {{hr_email}}\nĐiện thoại HR: {{hr_phone}}\n{{company_signature}}',
                'is_active': True,
                'is_default': True,
            }
        ],
    )


def downgrade() -> None:
    op.drop_index('uq_email_templates_active_default', table_name='email_templates')
    op.drop_table('email_templates')
