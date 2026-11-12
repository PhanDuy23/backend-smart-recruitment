"""Service xử lý embedding cho skills của CV.

Luồng:
    validate input -> encode text -> tạo entity -> lưu DB
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from uuid import uuid4

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from modules.ai.embed.dto.skills import SkillsEmbedInputDTO
from modules.ai.embed.encoder.main import embed
from modules.ai.embed.persistence.entity.cv_embedding_model import CvEmbeddingModel
from modules.ai.embed.persistence.entity.enums import EmbeddingType

logger = logging.getLogger(__name__)

_SKILL_PREFIX = 'có kinh nghiệm '


def _validate(input: SkillsEmbedInputDTO) -> str | None:
    """Gộp tên skill thành một chuỗi có prefix tìm kiếm.

    Returns:
        Chuỗi embed nếu có ít nhất một tên skill hợp lệ, None nếu bỏ qua.
    """
    names = [
        skill.name.strip()
        for skill in input.skills
        if skill.name and skill.name.strip()
    ]
    if not names:
        logger.debug('cv_id=%s: no skill names to embed, skip', input.cv_id)
        return None
    return f'{_SKILL_PREFIX}{", ".join(names)}'


async def embed_skills(input: SkillsEmbedInputDTO, session: AsyncSession) -> None:
    """Validate, encode skills và lưu vector vào DB."""
    content = _validate(input)
    if content is None:
        return

    result = await asyncio.to_thread(embed, content)
    content_hash = hashlib.sha256(content.encode()).hexdigest()

    logger.debug(
        'cv_id=%s skills encoded, model=%s, dim=%d',
        input.cv_id,
        result.model,
        result.dim,
    )

    await session.execute(
        delete(CvEmbeddingModel).where(
            CvEmbeddingModel.cv_id == input.cv_id,
            CvEmbeddingModel.embedding_type == EmbeddingType.SKILLS,
            CvEmbeddingModel.chunk_index == 0,
        )
    )

    record = CvEmbeddingModel(
        id=uuid4(),
        cv_id=input.cv_id,
        embedding_type=EmbeddingType.SKILLS,
        chunk_index=0,
        chunk_count=1,
        content=content,
        content_hash=content_hash,
        embedding=result.vector,
        embedding_model=result.model,
        embedding_dim=result.dim,
    )
    session.add(record)
    await session.flush()

    logger.info(
        'cv_id=%s skills embedding saved, id=%s',
        input.cv_id,
        record.id,
    )
