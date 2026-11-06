from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from modules.ai.embed.dto.jd_requirements import JdRequirementsEmbedInputDTO
from modules.ai.embed.persistence.entity.enums import JdEmbeddingType
from modules.ai.embed.service.jd_embed_store import upsert_jd_embedding

logger = logging.getLogger(__name__)


def _validate(input: JdRequirementsEmbedInputDTO) -> str | None:
    parts: list[str] = []
    experience = (
        input.required_experience.strip() if input.required_experience else ''
    )
    if experience:
        parts.append(experience)
    months = input.min_experience_months
    if months is not None and months > 0:
        parts.append(f'Tối thiểu {months} tháng kinh nghiệm.')
    if not parts:
        logger.debug('jd_id=%s: no requirements to embed, skip', input.jd_id)
        return None
    return '\n'.join(parts)


async def embed_jd_requirements(
    input: JdRequirementsEmbedInputDTO, session: AsyncSession
) -> None:
    content = _validate(input)
    if content is None:
        return
    await upsert_jd_embedding(
        session,
        jd_id=input.jd_id,
        embedding_type=JdEmbeddingType.REQUIREMENTS,
        content=content,
    )
