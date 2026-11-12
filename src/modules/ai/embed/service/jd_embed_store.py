"""Upsert một vector JD vào jd_embeddings."""

from __future__ import annotations

import logging
from uuid import UUID, uuid4

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from modules.ai.embed.encoder.main import embed
from modules.ai.embed.persistence.entity.enums import JdEmbeddingType
from modules.ai.embed.persistence.entity.jd_embedding_model import JdEmbeddingModel

logger = logging.getLogger(__name__)


async def upsert_jd_embedding(
    session: AsyncSession,
    *,
    jd_id: UUID,
    embedding_type: JdEmbeddingType,
    content: str,
) -> None:
    text = content.strip()
    if not text:
        return

    result = embed(text)
    content_hash = JdEmbeddingModel.hash_content(text)

    await session.execute(
        delete(JdEmbeddingModel).where(
            JdEmbeddingModel.jd_id == jd_id,
            JdEmbeddingModel.embedding_type == embedding_type,
            JdEmbeddingModel.chunk_index == 0,
        )
    )

    record = JdEmbeddingModel(
        id=uuid4(),
        jd_id=jd_id,
        embedding_type=embedding_type,
        chunk_index=0,
        chunk_count=1,
        content=text,
        content_hash=content_hash,
        embedding=result.vector,
        embedding_model=result.model,
        embedding_dim=result.dim,
    )
    session.add(record)
    await session.flush()

    logger.info(
        'jd_id=%s %s embedding saved, id=%s',
        jd_id,
        embedding_type.value,
        record.id,
    )
