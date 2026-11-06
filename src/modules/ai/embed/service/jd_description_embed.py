from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from modules.ai.embed.dto.jd_description import JdDescriptionEmbedInputDTO
from modules.ai.embed.persistence.entity.enums import JdEmbeddingType
from modules.ai.embed.service.jd_embed_store import upsert_jd_embedding

logger = logging.getLogger(__name__)


def _validate(input: JdDescriptionEmbedInputDTO) -> str | None:
    description = input.description.strip() if input.description else ''
    if not description:
        logger.debug('jd_id=%s: description empty, skip', input.jd_id)
        return None
    return description


async def embed_jd_description(
    input: JdDescriptionEmbedInputDTO, session: AsyncSession
) -> None:
    content = _validate(input)
    if content is None:
        return
    await upsert_jd_embedding(
        session,
        jd_id=input.jd_id,
        embedding_type=JdEmbeddingType.DESCRIPTION,
        content=content,
    )
