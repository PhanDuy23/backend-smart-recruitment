"""Tests embed_incremental helpers."""

from __future__ import annotations

from modules.ai.embed.persistence.entity.enums import EmbeddingType, JdEmbeddingType
from modules.ai.embed.service.embed_incremental import (
    embedding_types_to_refresh,
    jd_types_to_refresh,
    multi_chunk_type_signature,
)


def test_multi_chunk_signature_order_independent_of_build_order() -> None:
    a = multi_chunk_type_signature([(0, 'hash-a'), (1, 'hash-b')])
    b = multi_chunk_type_signature([(1, 'hash-b'), (0, 'hash-a')])
    assert a == b


def test_embedding_types_to_refresh_only_changed() -> None:
    desired = {
        EmbeddingType.PROFILE: 'p1',
        EmbeddingType.SKILLS: 's1',
    }
    existing = {
        EmbeddingType.PROFILE: 'p1',
        EmbeddingType.SKILLS: 's0',
    }
    refresh = embedding_types_to_refresh(
        desired,
        existing,
        considered=(EmbeddingType.PROFILE, EmbeddingType.SKILLS),
    )
    assert refresh == {EmbeddingType.SKILLS}


def test_jd_types_to_refresh_when_section_removed() -> None:
    desired = {JdEmbeddingType.DESCRIPTION: 'd1', JdEmbeddingType.SKILLS: None}
    existing = {JdEmbeddingType.DESCRIPTION: 'd1', JdEmbeddingType.SKILLS: 'sk-old'}
    refresh = jd_types_to_refresh(
        desired,
        existing,
        considered=(JdEmbeddingType.DESCRIPTION, JdEmbeddingType.SKILLS),
    )
    assert refresh == {JdEmbeddingType.SKILLS}