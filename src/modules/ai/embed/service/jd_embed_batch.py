"""Embed skills, description và requirements của JD trong một lần batch encode."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from uuid import uuid4

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from modules.ai.embed.dto.jd_description import JdDescriptionEmbedInputDTO
from modules.ai.embed.dto.jd_embed_input import JdEmbedInputDTO
from modules.ai.embed.dto.jd_requirements import JdRequirementsEmbedInputDTO
from modules.ai.embed.dto.jd_skills import JdSkillsEmbedInputDTO
from modules.ai.embed.encoder.main import embed_batch
from modules.ai.embed.persistence.entity.enums import JdEmbeddingType
from modules.ai.embed.persistence.entity.jd_embedding_model import JdEmbeddingModel
from modules.ai.embed.service.jd_description_embed import _validate as _validate_description
from modules.ai.embed.service.jd_requirements_embed import (
    _validate as _validate_requirements,
)
from modules.ai.embed.service.jd_skills_embed import _validate as _validate_skills

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class _JdEmbedChunk:
    embedding_type: JdEmbeddingType
    content: str


def _build_chunks(input: JdEmbedInputDTO) -> list[_JdEmbedChunk]:
    chunks: list[_JdEmbedChunk] = []

    if input.skills:
        skills_text = _validate_skills(
            JdSkillsEmbedInputDTO(jd_id=input.jd_id, skills=input.skills)
        )
        if skills_text:
            chunks.append(_JdEmbedChunk(JdEmbeddingType.SKILLS, skills_text))

    if input.description:
        description = _validate_description(
            JdDescriptionEmbedInputDTO(
                jd_id=input.jd_id,
                description=input.description,
            )
        )
        if description:
            chunks.append(_JdEmbedChunk(JdEmbeddingType.DESCRIPTION, description))

    if input.required_experience or (
        input.min_experience_months is not None
        and input.min_experience_months > 0
    ):
        requirements = _validate_requirements(
            JdRequirementsEmbedInputDTO(
                jd_id=input.jd_id,
                required_experience=input.required_experience or '',
                min_experience_months=input.min_experience_months,
            )
        )
        if requirements:
            chunks.append(_JdEmbedChunk(JdEmbeddingType.REQUIREMENTS, requirements))

    return chunks


async def embed_jd_batch(input: JdEmbedInputDTO, session: AsyncSession) -> None:
    chunks = _build_chunks(input)
    if not chunks:
        logger.debug('jd_id=%s: no embeddable JD sections, skip', input.jd_id)
        return

    for chunk in chunks:
        await session.execute(
            delete(JdEmbeddingModel).where(
                JdEmbeddingModel.jd_id == input.jd_id,
                JdEmbeddingModel.embedding_type == chunk.embedding_type,
                JdEmbeddingModel.chunk_index == 0,
            )
        )

    texts = [chunk.content for chunk in chunks]
    results = await asyncio.to_thread(embed_batch, texts)

    for chunk, result in zip(chunks, results, strict=True):
        content_hash = JdEmbeddingModel.hash_content(chunk.content)
        session.add(
            JdEmbeddingModel(
                id=uuid4(),
                jd_id=input.jd_id,
                embedding_type=chunk.embedding_type,
                chunk_index=0,
                chunk_count=1,
                content=chunk.content,
                content_hash=content_hash,
                embedding=result.vector,
                embedding_model=result.model,
                embedding_dim=result.dim,
            )
        )

    await session.flush()
    logger.info(
        'jd_id=%s batch-saved %d embedding(s) (skills/description/requirements)',
        input.jd_id,
        len(chunks),
    )
