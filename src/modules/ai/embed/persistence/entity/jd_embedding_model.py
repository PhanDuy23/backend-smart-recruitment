import hashlib
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from modules.ai.embed.persistence.entity.enums import JdEmbeddingType
from modules.ai.embed.persistence.entity.jd_embedding import JdEmbedding
from core.persistence.orm import AppBase


class JdEmbeddingModel(AppBase):
    __tablename__ = 'jd_embeddings'
    __table_args__ = (
        UniqueConstraint(
            'jd_id',
            'embedding_type',
            'chunk_index',
            name='uq_jd_embeddings_jd_id_type_chunk',
        ),
        Index('ix_jd_embeddings_embedding_type', 'embedding_type'),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)

    jd_id: Mapped[UUID] = mapped_column(
        ForeignKey('job_descriptions.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )

    embedding_type: Mapped[JdEmbeddingType] = mapped_column(
        Enum(
            JdEmbeddingType,
            name='jdembeddingtype',
            values_callable=lambda enum: [member.value for member in enum],
        ),
        nullable=False,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    embedding: Mapped[list[float]] = mapped_column(Vector(1024), nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(100), nullable=False)
    embedding_dim: Mapped[int] = mapped_column(Integer, nullable=False, default=1024)

    metadata_: Mapped[dict[str, Any] | None] = mapped_column(
        'metadata', JSONB, nullable=True
    )

    # DB migration has NOT NULL timestamps without server DEFAULT; ORM must send
    # values on INSERT (server_default alone does not populate omitted columns).
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    @staticmethod
    def hash_content(content: str) -> str:
        return hashlib.sha256(content.encode()).hexdigest()

    def to_entity(self) -> JdEmbedding:
        return JdEmbedding(
            id=self.id,
            jd_id=self.jd_id,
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
    def from_entity(cls, entity: JdEmbedding) -> 'JdEmbeddingModel':
        return cls(
            id=entity.id,
            jd_id=entity.jd_id,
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
