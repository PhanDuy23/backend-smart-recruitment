from dataclasses import dataclass
from typing import Any
from uuid import UUID


@dataclass
class CvEmbedding:
    """Domain entity cho vector embedding cua mot doan noi dung trong CV."""

    id: UUID
    cv_id: UUID
    tenant_id: UUID
    embedding_type: str
    chunk_index: int
    chunk_count: int
    content: str
    content_hash: str
    embedding: list[float]
    embedding_model: str
    embedding_dim: int
    metadata: dict[str, Any] | None
    created_at: float
    updated_at: float
