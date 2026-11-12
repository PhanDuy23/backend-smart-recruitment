from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from modules.ai.embed.dto.jd_skills import JdSkillsEmbedInputDTO
from modules.ai.embed.persistence.entity.enums import JdEmbeddingType
from modules.ai.embed.service.jd_embed_store import upsert_jd_embedding

logger = logging.getLogger(__name__)

_SKILL_PREFIX = 'kỹ năng yêu cầu: '


def _validate(input: JdSkillsEmbedInputDTO) -> str | None:
    names = [name.strip() for name in input.skills if name and name.strip()]
    if not names:
        logger.debug('jd_id=%s: no skills to embed, skip', input.jd_id)
        return None
    return f'{_SKILL_PREFIX}{", ".join(names)}'


async def embed_jd_skills(input: JdSkillsEmbedInputDTO, session: AsyncSession) -> None:
    content = _validate(input)
    if content is None:
        return
    await upsert_jd_embedding(
        session,
        jd_id=input.jd_id,
        embedding_type=JdEmbeddingType.SKILLS,
        content=content,
    )
