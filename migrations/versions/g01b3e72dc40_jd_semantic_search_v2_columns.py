"""Add semantic search v2 columns to job_descriptions.

Revision ID: g01b3e72dc40
Revises: fa87ce46db27
Branch Labels: None
Depends On: None
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = 'g01b3e72dc40'
down_revision = 'fa87ce46db27'
branch_labels = None
depends_on = None

_TABLE = 'job_descriptions'


def upgrade() -> None:
    # 1. Khoảng kinh nghiệm mở rộng
    op.add_column(_TABLE, sa.Column('max_experience_months', sa.Integer(), nullable=True))

    # 2. Phân tầng kỹ năng phục vụ chấm điểm
    op.add_column(
        _TABLE,
        sa.Column(
            'must_have_skills',
            JSONB(),
            nullable=False,
            server_default='[]',
        ),
    )
    op.add_column(
        _TABLE,
        sa.Column(
            'nice_to_have_skills',
            JSONB(),
            nullable=False,
            server_default='[]',
        ),
    )

    # 3. Ngữ cảnh nghiệp vụ & kỹ thuật
    op.add_column(
        _TABLE,
        sa.Column('domains', JSONB(), nullable=False, server_default='[]'),
    )
    op.add_column(
        _TABLE,
        sa.Column('technical_focus', JSONB(), nullable=False, server_default='[]'),
    )

    # 4. Học vấn, ngoại ngữ, chứng chỉ
    op.add_column(
        _TABLE,
        sa.Column('education', JSONB(), nullable=False, server_default='{}'),
    )
    op.add_column(
        _TABLE,
        sa.Column('languages', JSONB(), nullable=False, server_default='[]'),
    )
    op.add_column(
        _TABLE,
        sa.Column('certifications', JSONB(), nullable=False, server_default='{}'),
    )

    # 5. Trạng thái parse & trọng số chấm điểm
    op.add_column(
        _TABLE,
        sa.Column(
            'parse_status',
            sa.String(30),
            nullable=False,
            server_default='PENDING',
        ),
    )
    op.add_column(
        _TABLE,
        sa.Column(
            'scoring_weights',
            JSONB(),
            nullable=False,
            server_default='''{
                "tech_skills": 0.30,
                "experience_depth": 0.35,
                "domain_semantic": 0.15,
                "education": 0.10,
                "language_cert": 0.10
            }''',
        ),
    )

    # 6. Check constraint cho parse_status
    op.create_check_constraint(
        'ck_job_descriptions_parse_status',
        _TABLE,
        "parse_status IN ('PENDING', 'PARSED', 'VERIFIED_BY_HR', 'FAILED')",
    )


def downgrade() -> None:
    op.drop_constraint('ck_job_descriptions_parse_status', _TABLE, type_='check')
    op.drop_column(_TABLE, 'scoring_weights')
    op.drop_column(_TABLE, 'parse_status')
    op.drop_column(_TABLE, 'certifications')
    op.drop_column(_TABLE, 'languages')
    op.drop_column(_TABLE, 'education')
    op.drop_column(_TABLE, 'technical_focus')
    op.drop_column(_TABLE, 'domains')
    op.drop_column(_TABLE, 'nice_to_have_skills')
    op.drop_column(_TABLE, 'must_have_skills')
    op.drop_column(_TABLE, 'max_experience_months')
