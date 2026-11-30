"""Pipeline embedding chính cho job description."""

from __future__ import annotations

import logging
from uuid import UUID

from sqlactive import DBConnection

from modules.ai.embed.dto.jd_embed_input import JdEmbedInputDTO
from modules.ai.embed.service.jd_embed_batch import embed_jd_batch
from modules.recruitment_sessions.models import JobDescriptionModel

logger = logging.getLogger(__name__)


def build_jd_embed_input(jd: JobDescriptionModel) -> JdEmbedInputDTO:
    """Chuyển JobDescriptionModel thành input embed (chỉ field ngữ nghĩa)."""
    return JdEmbedInputDTO(
        jd_id=jd.id,
        skills=list(jd.skills or []),
        description=jd.description,
        required_experience=jd.required_experience,
        min_experience_months=jd.min_experience_months,
    )


def build_jd_embed_input_from_fields(
    *,
    jd_id: UUID,
    skills: list[str] | None = None,
    description: str | None = None,
    required_experience: str | None = None,
    min_experience_months: int | None = None,
) -> JdEmbedInputDTO:
    return JdEmbedInputDTO(
        jd_id=jd_id,
        skills=list(skills or []),
        description=description,
        required_experience=required_experience,
        min_experience_months=min_experience_months,
    )


async def embedding_jd(input: JdEmbedInputDTO, conn: DBConnection) -> None:
    """Embed skills, description và required_experience của một JD."""
    logger.info('Starting JD embedding pipeline for jd_id=%s', input.jd_id)

    async with conn.async_sessionmaker() as session:
        await embed_jd_batch(input, session)
        await session.commit()

    logger.info('JD embedding pipeline completed for jd_id=%s', input.jd_id)
