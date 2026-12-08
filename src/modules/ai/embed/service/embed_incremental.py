"""So sánh content_hash để chỉ re-embed section/type đã đổi."""

from __future__ import annotations

import hashlib

from modules.ai.embed.persistence.entity.cv_embedding_model import CvEmbeddingModel
from modules.ai.embed.persistence.entity.enums import EmbeddingType, JdEmbeddingType


def multi_chunk_type_signature(
    chunks: list[tuple[int, str]],
) -> str | None:
    """Signature cho type nhiều chunk (experience/project) từ (chunk_index, content_hash)."""
    if not chunks:
        return None
    body = '|'.join(
        f'{index}:{content_hash}'
        for index, content_hash in sorted(chunks, key=lambda item: item[0])
    )
    return hashlib.sha256(body.encode()).hexdigest()


def single_text_hash(text: str | None) -> str | None:
    if not text:
        return None
    return CvEmbeddingModel.hash_content(text)


def embedding_types_to_refresh(
    desired: dict[EmbeddingType, str | None],
    existing: dict[EmbeddingType, str | None],
    *,
    considered: tuple[EmbeddingType, ...],
) -> set[EmbeddingType]:
    """Type cần xóa + encode lại khi signature đổi (kể cả từ có → rỗng)."""
    refresh: set[EmbeddingType] = set()
    for embed_type in considered:
        if desired.get(embed_type) != existing.get(embed_type):
            refresh.add(embed_type)
    return refresh


def jd_types_to_refresh(
    desired: dict[JdEmbeddingType, str | None],
    existing: dict[JdEmbeddingType, str | None],
    *,
    considered: tuple[JdEmbeddingType, ...],
) -> set[JdEmbeddingType]:
    refresh: set[JdEmbeddingType] = set()
    for jd_type in considered:
        if desired.get(jd_type) != existing.get(jd_type):
            refresh.add(jd_type)
    return refresh