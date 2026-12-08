"""Embed CV sections (PROFILE, SKILLS, EXPERIENCE, PROJECT, EDUCATION, CERTIFICATE)."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from modules.ai.embed.dto.cv_embed_input import CvEmbedInputDTO
from modules.ai.embed.encoder.main import embed_batch
from modules.ai.embed.persistence.entity.cv_embedding_model import CvEmbeddingModel
from modules.ai.embed.persistence.entity.enums import EmbeddingType
from modules.ai.embed.service.embed_incremental import (
    embedding_types_to_refresh,
    multi_chunk_type_signature,
    single_text_hash,
)
from modules.ai.embed.text.cv import (
    format_certificates,
    format_educations,
    format_profile,
    format_project,
    format_skills,
    format_work_experience,
)

logger = logging.getLogger(__name__)

_CV_INCREMENTAL_TYPES: tuple[EmbeddingType, ...] = (
    EmbeddingType.PROFILE,
    EmbeddingType.SKILLS,
    EmbeddingType.EXPERIENCE,
    EmbeddingType.PROJECT,
    EmbeddingType.EDUCATION,
    EmbeddingType.CERTIFICATE,
)


@dataclass(frozen=True, slots=True)
class _CvEmbedChunk:
    embedding_type: EmbeddingType
    chunk_index: int
    chunk_count: int
    content: str
    metadata: dict[str, Any] | None = None


def _proven_keys(profile) -> set[str]:
    return {
        p.canonical.lower()
        for p in profile.proven_skills
        if p.canonical
    }


def _build_chunks(input: CvEmbedInputDTO) -> list[_CvEmbedChunk]:
    chunks: list[_CvEmbedChunk] = []

    profile_text = format_profile(input.profile)
    if profile_text:
        chunks.append(
            _CvEmbedChunk(EmbeddingType.PROFILE, 0, 1, profile_text, None),
        )

    skills_text = format_skills(input.skills, _proven_keys(input.profile))
    if skills_text:
        chunks.append(_CvEmbedChunk(EmbeddingType.SKILLS, 0, 1, skills_text, None))

    experience_texts: list[tuple[str, str | None]] = []
    for we in input.work_experiences:
        text = format_work_experience(we)
        if text:
            experience_texts.append((text, we.id))
    if experience_texts:
        exp_count = len(experience_texts)
        for idx, (content, source_id) in enumerate(experience_texts):
            meta = {'source_id': source_id} if source_id else None
            chunks.append(
                _CvEmbedChunk(
                    EmbeddingType.EXPERIENCE,
                    idx,
                    exp_count,
                    content,
                    meta,
                ),
            )

    project_texts: list[tuple[str, str | None]] = []
    for proj in input.projects:
        text = format_project(proj)
        if text:
            project_texts.append((text, proj.id))
    if project_texts:
        proj_count = len(project_texts)
        for idx, (content, source_id) in enumerate(project_texts):
            meta = {'source_id': source_id} if source_id else None
            chunks.append(
                _CvEmbedChunk(
                    EmbeddingType.PROJECT,
                    idx,
                    proj_count,
                    content,
                    meta,
                ),
            )

    edu_text = format_educations(input.educations)
    if edu_text:
        chunks.append(_CvEmbedChunk(EmbeddingType.EDUCATION, 0, 1, edu_text, None))

    cert_text = format_certificates(input.certificates)
    if cert_text:
        chunks.append(_CvEmbedChunk(EmbeddingType.CERTIFICATE, 0, 1, cert_text, None))

    return chunks


def _desired_type_signatures(chunks: list[_CvEmbedChunk]) -> dict[EmbeddingType, str | None]:
    by_type: dict[EmbeddingType, list[tuple[int, str]]] = {}
    for chunk in chunks:
        content_hash = CvEmbeddingModel.hash_content(chunk.content)
        by_type.setdefault(chunk.embedding_type, []).append(
            (chunk.chunk_index, content_hash),
        )

    desired: dict[EmbeddingType, str | None] = {
        embed_type: None for embed_type in _CV_INCREMENTAL_TYPES
    }
    for embed_type in _CV_INCREMENTAL_TYPES:
        parts = by_type.get(embed_type, [])
        if embed_type in (EmbeddingType.EXPERIENCE, EmbeddingType.PROJECT):
            desired[embed_type] = multi_chunk_type_signature(parts)
        elif parts:
            desired[embed_type] = parts[0][1]
        else:
            desired[embed_type] = None
    return desired


async def _load_existing_type_signatures(
    session: AsyncSession,
    cv_id,
) -> dict[EmbeddingType, str | None]:
    result = await session.execute(
        select(
            CvEmbeddingModel.embedding_type,
            CvEmbeddingModel.chunk_index,
            CvEmbeddingModel.content_hash,
        ).where(
            CvEmbeddingModel.cv_id == cv_id,
            CvEmbeddingModel.embedding_type.in_(_CV_INCREMENTAL_TYPES),
        )
    )
    grouped: dict[EmbeddingType, list[tuple[int, str]]] = {}
    for embed_type, chunk_index, content_hash in result.all():
        grouped.setdefault(embed_type, []).append((chunk_index, content_hash))

    existing: dict[EmbeddingType, str | None] = {
        embed_type: None for embed_type in _CV_INCREMENTAL_TYPES
    }
    for embed_type in _CV_INCREMENTAL_TYPES:
        parts = grouped.get(embed_type, [])
        if embed_type in (EmbeddingType.EXPERIENCE, EmbeddingType.PROJECT):
            existing[embed_type] = multi_chunk_type_signature(parts)
        elif parts:
            # Một chunk / type; lấy chunk_index 0 nếu có.
            zero = next((h for i, h in parts if i == 0), parts[0][1])
            existing[embed_type] = zero
        else:
            existing[embed_type] = None
    return existing


async def embed_cv_batch(input: CvEmbedInputDTO, session: AsyncSession) -> None:
    chunks = _build_chunks(input)
    desired = _desired_type_signatures(chunks)
    existing = await _load_existing_type_signatures(session, input.cv_id)
    refresh_types = embedding_types_to_refresh(
        desired,
        existing,
        considered=_CV_INCREMENTAL_TYPES,
    )

    # Legacy SUMMARY: xóa khi chạy pipeline (không encode).
    await session.execute(
        delete(CvEmbeddingModel).where(
            CvEmbeddingModel.cv_id == input.cv_id,
            CvEmbeddingModel.embedding_type == EmbeddingType.SUMMARY,
        )
    )

    if not refresh_types:
        await session.flush()
        logger.info(
            'cv_id=%s embed skip: all %d type(s) unchanged (no encode)',
            input.cv_id,
            len(_CV_INCREMENTAL_TYPES),
        )
        return

    for embed_type in refresh_types:
        await session.execute(
            delete(CvEmbeddingModel).where(
                CvEmbeddingModel.cv_id == input.cv_id,
                CvEmbeddingModel.embedding_type == embed_type,
            )
        )

    to_encode = [c for c in chunks if c.embedding_type in refresh_types]
    if not to_encode:
        await session.flush()
        logger.info(
            'cv_id=%s cleared empty embedding type(s): %s',
            input.cv_id,
            sorted(refresh_types, key=lambda t: t.value),
        )
        return

    texts = [chunk.content for chunk in to_encode]
    results = await asyncio.to_thread(embed_batch, texts)

    for chunk, result in zip(to_encode, results, strict=True):
        session.add(
            CvEmbeddingModel(
                id=uuid4(),
                cv_id=input.cv_id,
                embedding_type=chunk.embedding_type,
                chunk_index=chunk.chunk_index,
                chunk_count=chunk.chunk_count,
                content=chunk.content,
                content_hash=CvEmbeddingModel.hash_content(chunk.content),
                embedding=result.vector,
                embedding_model=result.model,
                embedding_dim=result.dim,
                metadata_=chunk.metadata,
            )
        )

    await session.flush()
    logger.info(
        'cv_id=%s saved %d embedding(s); refreshed types: %s',
        input.cv_id,
        len(to_encode),
        sorted(t.value for t in refresh_types),
    )