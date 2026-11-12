"""jd_embeddings table for job description vectors

Revision ID: f8a2c91d4e03
Revises: ce12ad34bf56
"""

from alembic import op
import pgvector.sqlalchemy
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'f8a2c91d4e03'
down_revision = 'ce12ad34bf56'
branch_labels = None
depends_on = None

JD_EMBEDDING_TYPE = postgresql.ENUM(
    'full',
    'role',
    'description',
    'requirements',
    'skills',
    'benefits',
    name='jdembeddingtype',
    create_type=False,
)


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS vector')
    JD_EMBEDDING_TYPE.create(op.get_bind(), checkfirst=True)
    op.create_table(
        'jd_embeddings',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('jd_id', sa.Uuid(), nullable=False),
        sa.Column('embedding_type', JD_EMBEDDING_TYPE, nullable=False),
        sa.Column('chunk_index', sa.Integer(), nullable=False),
        sa.Column('chunk_count', sa.Integer(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('content_hash', sa.String(length=64), nullable=False),
        sa.Column(
            'embedding',
            pgvector.sqlalchemy.vector.VECTOR(dim=1024),
            nullable=False,
        ),
        sa.Column('embedding_model', sa.String(length=100), nullable=False),
        sa.Column('embedding_dim', sa.Integer(), nullable=False),
        sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(), nullable=False),
        sa.Column('updated_at', sa.TIMESTAMP(), nullable=False),
        sa.ForeignKeyConstraint(
            ['jd_id'],
            ['job_descriptions.id'],
            name=op.f('fk_jd_embeddings_jd_id_job_descriptions'),
            ondelete='CASCADE',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_jd_embeddings')),
        sa.UniqueConstraint(
            'jd_id',
            'embedding_type',
            'chunk_index',
            name='uq_jd_embeddings_jd_id_type_chunk',
        ),
    )
    op.create_index(op.f('ix_jd_embeddings_jd_id'), 'jd_embeddings', ['jd_id'])
    op.create_index(
        'ix_jd_embeddings_embedding_type', 'jd_embeddings', ['embedding_type']
    )


def downgrade() -> None:
    op.drop_index('ix_jd_embeddings_embedding_type', table_name='jd_embeddings')
    op.drop_index(op.f('ix_jd_embeddings_jd_id'), table_name='jd_embeddings')
    op.drop_table('jd_embeddings')
    JD_EMBEDDING_TYPE.drop(op.get_bind(), checkfirst=True)
