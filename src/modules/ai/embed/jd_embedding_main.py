"""Pipeline embedding chính cho job description."""

from __future__ import annotations

import logging
from uuid import UUID

from sqlactive import DBConnection

from modules.ai.embed.dto.jd_description import JdDescriptionEmbedInputDTO
from modules.ai.embed.dto.jd_embed_input import JdEmbedInputDTO
from modules.ai.embed.dto.jd_requirements import JdRequirementsEmbedInputDTO
from modules.ai.embed.dto.jd_skills import JdSkillsEmbedInputDTO
from modules.ai.embed.service.jd_description_embed import embed_jd_description
from modules.ai.embed.service.jd_requirements_embed import embed_jd_requirements
from modules.ai.embed.service.jd_skills_embed import embed_jd_skills
from modules.jobs.models import JobDescriptionModel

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
        if input.skills:
            await embed_jd_skills(
                JdSkillsEmbedInputDTO(jd_id=input.jd_id, skills=input.skills),
                session,
            )

        if input.description:
            await embed_jd_description(
                JdDescriptionEmbedInputDTO(
                    jd_id=input.jd_id,
                    description=input.description,
                ),
                session,
            )

        if input.required_experience or (
            input.min_experience_months is not None
            and input.min_experience_months > 0
        ):
            await embed_jd_requirements(
                JdRequirementsEmbedInputDTO(
                    jd_id=input.jd_id,
                    required_experience=input.required_experience or '',
                    min_experience_months=input.min_experience_months,
                ),
                session,
            )

        await session.commit()

    logger.info('JD embedding pipeline completed for jd_id=%s', input.jd_id)
