"""Embed JD sections (DESCRIPTION, SKILLS, REQUIREMENTS)."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from modules.ai.embed.dto.jd_embed_input import JdEmbedInputDTO
from modules.ai.embed.encoder.main import embed_batch
from modules.ai.embed.persistence.entity.enums import JdEmbeddingType
from modules.ai.embed.persistence.entity.jd_embedding_model import JdEmbeddingModel
from modules.ai.embed.service.embed_incremental import jd_types_to_refresh, single_text_hash
from modules.ai.embed.text.jd import (
    format_jd_description,
    format_jd_requirements,
    format_jd_skills,
)

logger = logging.getLogger(__name__)

_JD_INCREMENTAL_TYPES: tuple[JdEmbeddingType, ...] = (
    JdEmbeddingType.SKILLS,
    JdEmbeddingType.DESCRIPTION,
    JdEmbeddingType.REQUIREMENTS,
)


@dataclass(frozen=True, slots=True)
class _JdEmbedChunk:
    embedding_type: JdEmbeddingType
    content: str


def _build_chunks(input: JdEmbedInputDTO) -> list[_JdEmbedChunk]:
    chunks: list[_JdEmbedChunk] = []

    skills_text = format_jd_skills(input)
    if skills_text:
        chunks.append(_JdEmbedChunk(JdEmbeddingType.SKILLS, skills_text))

    description_text = format_jd_description(input)
    if description_text:
        chunks.append(_JdEmbedChunk(JdEmbeddingType.DESCRIPTION, description_text))

    requirements_text = format_jd_requirements(input)
    if requirements_text:
        chunks.append(_JdEmbedChunk(JdEmbeddingType.REQUIREMENTS, requirements_text))

    return chunks


def _desired_jd_hashes(chunks: list[_JdEmbedChunk]) -> dict[JdEmbeddingType, str | None]:
    desired: dict[JdEmbeddingType, str | None] = {
        jd_type: None for jd_type in _JD_INCREMENTAL_TYPES
    }
    for chunk in chunks:
        desired[chunk.embedding_type] = single_text_hash(chunk.content)
    return desired


async def _load_existing_jd_hashes(
    session: AsyncSession,
    jd_id,
) -> dict[JdEmbeddingType, str | None]:
    result = await session.execute(
        select(
            JdEmbeddingModel.embedding_type,
            JdEmbeddingModel.content_hash,
        ).where(
            JdEmbeddingModel.jd_id == jd_id,
            JdEmbeddingModel.chunk_index == 0,
            JdEmbeddingModel.embedding_type.in_(_JD_INCREMENTAL_TYPES),
        )
    )
    existing: dict[JdEmbeddingType, str | None] = {
        jd_type: None for jd_type in _JD_INCREMENTAL_TYPES
    }
    for jd_type, content_hash in result.all():
        existing[jd_type] = content_hash
    return existing


async def embed_jd_batch(input: JdEmbedInputDTO, session: AsyncSession) -> None:
    chunks = _build_chunks(input)
    desired = _desired_jd_hashes(chunks)
    existing = await _load_existing_jd_hashes(session, input.jd_id)
    refresh_types = jd_types_to_refresh(
        desired,
        existing,
        considered=_JD_INCREMENTAL_TYPES,
    )

    if not refresh_types:
        await session.flush()
        logger.info(
            'jd_id=%s embed skip: all JD section(s) unchanged (no encode)',
            input.jd_id,
        )
        return

    for jd_type in refresh_types:
        await session.execute(
            delete(JdEmbeddingModel).where(
                JdEmbeddingModel.jd_id == input.jd_id,
                JdEmbeddingModel.embedding_type == jd_type,
            )
        )

    to_encode = [c for c in chunks if c.embedding_type in refresh_types]
    if not to_encode:
        await session.flush()
        logger.info(
            'jd_id=%s cleared empty JD section(s): %s',
            input.jd_id,
            sorted(t.value for t in refresh_types),
        )
        return

    texts = [chunk.content for chunk in to_encode]
    results = await asyncio.to_thread(embed_batch, texts)

    for chunk, result in zip(to_encode, results, strict=True):
        session.add(
            JdEmbeddingModel(
                id=uuid4(),
                jd_id=input.jd_id,
                embedding_type=chunk.embedding_type,
                chunk_index=0,
                chunk_count=1,
                content=chunk.content,
                content_hash=JdEmbeddingModel.hash_content(chunk.content),
                embedding=result.vector,
                embedding_model=result.model,
                embedding_dim=result.dim,
            )
        )

    await session.flush()
    logger.info(
        'jd_id=%s saved %d embedding(s); refreshed sections: %s',
        input.jd_id,
        len(to_encode),
        sorted(t.value for t in refresh_types),
    )