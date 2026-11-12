"""Embed summary, skills và projects của một CV trong một lần batch encode."""

from __future__ import annotations

import asyncio
import hashlib
import logging
from dataclasses import dataclass
from uuid import uuid4

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from modules.ai.embed.dto.cv_embed_input import CvEmbedInputDTO
from modules.ai.embed.dto.projects import ProjectsEmbedInputDTO
from modules.ai.embed.dto.skills import SkillsEmbedInputDTO
from modules.ai.embed.dto.summary import SummaryEmbedInputDTO
from modules.ai.embed.encoder.main import embed_batch
from modules.ai.embed.persistence.entity.cv_embedding_model import CvEmbeddingModel
from modules.ai.embed.persistence.entity.enums import EmbeddingType
from modules.ai.embed.service.project_embed import _validate_projects
from modules.ai.embed.service.skill_embed import _validate as _validate_skills
from modules.ai.embed.service.summary_embed import _validate as _validate_summary

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class _CvEmbedChunk:
    embedding_type: EmbeddingType
    chunk_index: int
    chunk_count: int
    content: str


def _build_chunks(input: CvEmbedInputDTO) -> list[_CvEmbedChunk]:
    chunks: list[_CvEmbedChunk] = []

    if input.summary:
        summary = _validate_summary(
            SummaryEmbedInputDTO(cv_id=input.cv_id, summary=input.summary)
        )
        if summary:
            chunks.append(
                _CvEmbedChunk(EmbeddingType.SUMMARY, 0, 1, summary),
            )

    if input.skills:
        skills_text = _validate_skills(
            SkillsEmbedInputDTO(cv_id=input.cv_id, skills=input.skills)
        )
        if skills_text:
            chunks.append(
                _CvEmbedChunk(EmbeddingType.SKILLS, 0, 1, skills_text),
            )

    if input.projects:
        project_texts = _validate_projects(input.projects)
        if project_texts:
            chunk_count = len(project_texts)
            for index, content in enumerate(project_texts):
                chunks.append(
                    _CvEmbedChunk(
                        EmbeddingType.PROJECT,
                        index,
                        chunk_count,
                        content,
                    )
                )

    return chunks


async def embed_cv_batch(input: CvEmbedInputDTO, session: AsyncSession) -> None:
    chunks = _build_chunks(input)
    if not chunks:
        logger.debug('cv_id=%s: no embeddable CV sections, skip', input.cv_id)
        return

    types_present = {chunk.embedding_type for chunk in chunks}
    if EmbeddingType.SUMMARY in types_present:
        await session.execute(
            delete(CvEmbeddingModel).where(
                CvEmbeddingModel.cv_id == input.cv_id,
                CvEmbeddingModel.embedding_type == EmbeddingType.SUMMARY,
                CvEmbeddingModel.chunk_index == 0,
            )
        )
    if EmbeddingType.SKILLS in types_present:
        await session.execute(
            delete(CvEmbeddingModel).where(
                CvEmbeddingModel.cv_id == input.cv_id,
                CvEmbeddingModel.embedding_type == EmbeddingType.SKILLS,
                CvEmbeddingModel.chunk_index == 0,
            )
        )
    if EmbeddingType.PROJECT in types_present:
        await session.execute(
            delete(CvEmbeddingModel).where(
                CvEmbeddingModel.cv_id == input.cv_id,
                CvEmbeddingModel.embedding_type == EmbeddingType.PROJECT,
            )
        )

    texts = [chunk.content for chunk in chunks]
    results = await asyncio.to_thread(embed_batch, texts)

    for chunk, result in zip(chunks, results, strict=True):
        content_hash = hashlib.sha256(chunk.content.encode()).hexdigest()
        session.add(
            CvEmbeddingModel(
                id=uuid4(),
                cv_id=input.cv_id,
                embedding_type=chunk.embedding_type,
                chunk_index=chunk.chunk_index,
                chunk_count=chunk.chunk_count,
                content=chunk.content,
                content_hash=content_hash,
                embedding=result.vector,
                embedding_model=result.model,
                embedding_dim=result.dim,
            )
        )

    await session.flush()
    logger.info(
        'cv_id=%s batch-saved %d embedding(s) (summary/skills/projects)',
        input.cv_id,
        len(chunks),
    )
