"""Service xu ly embedding cho summary cua CV.

Luong:
    validate input -> encode text -> tao entity -> luu DB
"""

from __future__ import annotations

import hashlib
import logging
from uuid import uuid4

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from modules.ai.embed.dto.summary import SummaryEmbedInputDTO
from modules.ai.embed.encoder.main import embed
from modules.ai.embed.persistence.entity.cv_embedding_model import CvEmbeddingModel
from modules.ai.embed.persistence.entity.enums import EmbeddingType

logger = logging.getLogger(__name__)


def _validate(input: SummaryEmbedInputDTO) -> str | None:
    """Kiem tra summary co gia tri de embed khong.

    Returns:
        summary string neu hop le, None neu bo qua.
    """
    summary = input.summary
    if not summary:
        logger.debug('cv_id=%s: summary is empty, skip', input.cv_id)
        return None
    summary = summary.strip()
    if not summary:
        logger.debug('cv_id=%s: summary is blank, skip', input.cv_id)
        return None
    return summary


async def embed_summary(input: SummaryEmbedInputDTO, session: AsyncSession) -> None:
    """Validate, encode summary va luu vector vao DB.

    Neu summary da duoc embed truoc do (re-embed), record cu se bi
    xoa va thay bang record moi.

    Args:
        input:   CvEmbedInputDTO chua cv_id, tenant_id va summary.
        session: SQLAlchemy async session de ghi vao DB.
    """
    summary = _validate(input)
    if summary is None:
        return

    # Encode
    result = embed(summary)
    content_hash = hashlib.sha256(summary.encode()).hexdigest()

    logger.debug(
        'cv_id=%s summary encoded, model=%s, dim=%d',
        input.cv_id,
        result.model,
        result.dim,
    )

    # Xoa record cu neu ton tai (upsert thu cong)
    await session.execute(
        delete(CvEmbeddingModel).where(
            CvEmbeddingModel.cv_id == input.cv_id,
            CvEmbeddingModel.embedding_type == EmbeddingType.SUMMARY,
            CvEmbeddingModel.chunk_index == 0,
        )
    )

    # Insert record moi
    record = CvEmbeddingModel(
        id=uuid4(),
        cv_id=input.cv_id,
        tenant_id=input.tenant_id,
        embedding_type=EmbeddingType.SUMMARY,
        chunk_index=0,
        chunk_count=1,
        content=summary,
        content_hash=content_hash,
        embedding=result.vector,
        embedding_model=result.model,
        embedding_dim=result.dim,
    )
    session.add(record)
    await session.flush()

    logger.info(
        'cv_id=%s summary embedding saved, id=%s',
        input.cv_id,
        record.id,
    )
