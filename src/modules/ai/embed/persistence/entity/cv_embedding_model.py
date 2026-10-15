import hashlib
from typing import Any
from uuid import UUID, uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import Enum, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from modules.ai.embed.persistence.entity.cv_embedding import CvEmbedding
from modules.ai.embed.persistence.entity.enums import EmbeddingType
from modules.cv.infrastructure.persistence.models.orm import BaseModel


class CvEmbeddingModel(BaseModel):
    __tablename__ = 'cv_embeddings'
    __table_args__ = (
        UniqueConstraint(
            'cv_id',
            'embedding_type',
            'chunk_index',
            name='uq_cv_embeddings_cv_id_type_chunk',
        ),
        Index('ix_cv_embeddings_tenant_id_type', 'tenant_id', 'embedding_type'),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)

    # Scope
    cv_id: Mapped[UUID] = mapped_column(
        ForeignKey('cvs.id', ondelete='CASCADE'), nullable=False, index=True
    )
    tenant_id: Mapped[UUID] = mapped_column(nullable=False)

    # Embedding metadata
    embedding_type: Mapped[EmbeddingType] = mapped_column(
        Enum(EmbeddingType), nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # Content
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    # Vector  (1024 dims: BAAI/bge-m3)
    embedding: Mapped[list[float]] = mapped_column(Vector(1024), nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(100), nullable=False)
    embedding_dim: Mapped[int] = mapped_column(Integer, nullable=False, default=1024)

    # Extra  (column name 'metadata' -- 'metadata_' avoids clash with SQLAlchemy attr)
    metadata_: Mapped[dict[str, Any] | None] = mapped_column(
        'metadata', JSONB, nullable=True
    )

    # Helpers
    @staticmethod
    def hash_content(content: str) -> str:
        """SHA-256 hash of content text (hex, 64 chars)."""
        return hashlib.sha256(content.encode()).hexdigest()

    def to_entity(self) -> CvEmbedding:
        return CvEmbedding(
            id=self.id,
            cv_id=self.cv_id,
            tenant_id=self.tenant_id,
            embedding_type=self.embedding_type,
            chunk_index=self.chunk_index,
            chunk_count=self.chunk_count,
            content=self.content,
            content_hash=self.content_hash,
            embedding=list(self.embedding),
            embedding_model=self.embedding_model,
            embedding_dim=self.embedding_dim,
            metadata=self.metadata_,
            created_at=self.created_at.timestamp(),
            updated_at=self.updated_at.timestamp(),
        )

    @classmethod
    def from_entity(cls, entity: CvEmbedding) -> 'CvEmbeddingModel':
        return cls(
            id=entity.id,
            cv_id=entity.cv_id,
            tenant_id=entity.tenant_id,
            embedding_type=entity.embedding_type,
            chunk_index=entity.chunk_index,
            chunk_count=entity.chunk_count,
            content=entity.content,
            content_hash=entity.content_hash,
            embedding=entity.embedding,
            embedding_model=entity.embedding_model,
            embedding_dim=entity.embedding_dim,
            metadata_=entity.metadata,
        )
