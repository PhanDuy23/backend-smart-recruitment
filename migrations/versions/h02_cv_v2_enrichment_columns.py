"""CV v2 enrichment columns for semantic search v2.

Revision ID: h02_cv_v2_enrichment_columns
Revises: h01_cv_structured_json
Create Date: 2026-12-01
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = 'h02_cv_v2_enrichment_columns'
down_revision = 'h01_cv_structured_json'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── work_experiences ──────────────────────────────────────────────────────
    op.add_column('work_experiences', sa.Column('duration_months', sa.Integer(), nullable=True))
    op.add_column('work_experiences', sa.Column('skills_canonical', JSONB(), nullable=False, server_default='[]'))
    op.add_column('work_experiences', sa.Column('domains', JSONB(), nullable=False, server_default='[]'))
    op.add_column('work_experiences', sa.Column('technical_focus', JSONB(), nullable=False, server_default='[]'))
    op.add_column('work_experiences', sa.Column('depth_evaluation', JSONB(), nullable=True))
    op.create_index(
        'idx_work_experiences_skills_canonical',
        'work_experiences', ['skills_canonical'],
        postgresql_using='gin',
    )

    # ── projects ──────────────────────────────────────────────────────────────
    op.add_column('projects', sa.Column('duration_months', sa.Integer(), nullable=True))
    op.add_column('projects', sa.Column('has_public_repo', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('projects', sa.Column('skills_canonical', JSONB(), nullable=False, server_default='[]'))
    op.add_column('projects', sa.Column('domains', JSONB(), nullable=False, server_default='[]'))
    op.add_column('projects', sa.Column('technical_focus', JSONB(), nullable=False, server_default='[]'))
    op.add_column('projects', sa.Column('depth_evaluation', JSONB(), nullable=True))
    op.create_index(
        'idx_projects_skills_canonical',
        'projects', ['skills_canonical'],
        postgresql_using='gin',
    )

    # ── educations ─────────────────────────────────────────────────────────────
    op.add_column('educations', sa.Column('is_tech_major', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('educations', sa.Column('gpa_scale', sa.Numeric(4, 1), nullable=True))

    # ── certificates ───────────────────────────────────────────────────────────
    op.add_column('certificates', sa.Column('credibility_tier', sa.String(30), nullable=True))
    op.create_check_constraint(
        'ck_certificates_credibility_tier',
        'certificates',
        "credibility_tier IN ('industry_recognized', 'course_completion', 'other')",
    )

    # ── skills ─────────────────────────────────────────────────────────────────
    op.add_column('skills', sa.Column('canonical', sa.String(100), nullable=True))
    op.create_index('idx_skills_canonical', 'skills', ['canonical'])

    # ── cvs ───────────────────────────────────────────────────────────────────
    op.add_column('cvs', sa.Column('experience_stats', JSONB(), nullable=True))
    op.add_column('cvs', sa.Column('proven_skills', JSONB(), nullable=False, server_default='[]'))
    op.add_column('cvs', sa.Column('red_flags', JSONB(), nullable=True))


def downgrade() -> None:
    # cvs
    op.drop_column('cvs', 'red_flags')
    op.drop_column('cvs', 'proven_skills')
    op.drop_column('cvs', 'experience_stats')
    # skills
    op.drop_index('idx_skills_canonical', 'skills')
    op.drop_column('skills', 'canonical')
    # certificates
    op.drop_constraint('ck_certificates_credibility_tier', 'certificates', type_='check')
    op.drop_column('certificates', 'credibility_tier')
    # educations
    op.drop_column('educations', 'gpa_scale')
    op.drop_column('educations', 'is_tech_major')
    # projects
    op.drop_index('idx_projects_skills_canonical', 'projects')
    op.drop_column('projects', 'depth_evaluation')
    op.drop_column('projects', 'technical_focus')
    op.drop_column('projects', 'domains')
    op.drop_column('projects', 'skills_canonical')
    op.drop_column('projects', 'has_public_repo')
    op.drop_column('projects', 'duration_months')
    # work_experiences
    op.drop_index('idx_work_experiences_skills_canonical', 'work_experiences')
    op.drop_column('work_experiences', 'depth_evaluation')
    op.drop_column('work_experiences', 'technical_focus')
    op.drop_column('work_experiences', 'domains')
    op.drop_column('work_experiences', 'skills_canonical')
    op.drop_column('work_experiences', 'duration_months')
