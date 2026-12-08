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
    """Map JobDescriptionModel → embed input (không benefits / contact)."""
    return JdEmbedInputDTO(
        jd_id=jd.id,
        role=jd.role,
        level=jd.level,
        description=jd.description,
        domains=list(jd.domains or []),
        technical_focus=list(jd.technical_focus or []),
        skills=list(jd.skills or []),
        must_have_skills=list(jd.must_have_skills or []),
        nice_to_have_skills=list(jd.nice_to_have_skills or []),
        required_experience=jd.required_experience or None,
        min_experience_months=jd.min_experience_months,
        max_experience_months=jd.max_experience_months,
        education=dict(jd.education or {}),
        languages=list(jd.languages or []),
        certifications=dict(jd.certifications or {}),
    )


def build_jd_embed_input_from_fields(
    *,
    jd_id: UUID,
    skills: list[str] | None = None,
    description: str | None = None,
    required_experience: str | None = None,
    min_experience_months: int | None = None,
) -> JdEmbedInputDTO:
    """Giữ cho test cũ — chỉ field tối thiểu."""
    return JdEmbedInputDTO(
        jd_id=jd_id,
        skills=list(skills or []),
        description=description,
        required_experience=required_experience,
        min_experience_months=min_experience_months,
    )


async def embedding_jd(input: JdEmbedInputDTO, conn: DBConnection) -> None:
    """Embed DESCRIPTION, SKILLS, REQUIREMENTS của một JD."""
    logger.info('Starting JD embedding pipeline for jd_id=%s', input.jd_id)

    async with conn.async_sessionmaker() as session:
        await embed_jd_batch(input, session)
        await session.commit()

    logger.info('JD embedding pipeline completed for jd_id=%s', input.jd_id)