"""Service xử lý embedding cho projects của CV — mỗi dự án một vector."""

from __future__ import annotations

import asyncio
import hashlib
import logging
from uuid import uuid4

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from modules.ai.embed.dto.project import ProjectEmbedInputDTO
from modules.ai.embed.dto.projects import ProjectsEmbedInputDTO
from modules.ai.embed.encoder.main import embed
from modules.ai.embed.persistence.entity.cv_embedding_model import CvEmbeddingModel
from modules.ai.embed.persistence.entity.enums import EmbeddingType

logger = logging.getLogger(__name__)

_PROJECT_PREFIX = 'có kinh nghiệm làm dự án '


def _validate_project(project: ProjectEmbedInputDTO) -> str | None:
    name = project.name.strip() if project.name else ''
    if not name:
        return None
    return f'{_PROJECT_PREFIX}{name}'


def _validate_projects(projects: list[ProjectEmbedInputDTO]) -> list[str]:
    contents: list[str] = []
    for project in projects:
        content = _validate_project(project)
        if content is not None:
            contents.append(content)
    return contents


async def embed_projects(
    input: ProjectsEmbedInputDTO,
    session: AsyncSession,
) -> None:
    """Validate, encode từng project và lưu vector vào DB."""
    contents = _validate_projects(input.projects)
    if not contents:
        logger.debug('cv_id=%s: no project names to embed, skip', input.cv_id)
        return

    await session.execute(
        delete(CvEmbeddingModel).where(
            CvEmbeddingModel.cv_id == input.cv_id,
            CvEmbeddingModel.embedding_type == EmbeddingType.PROJECT,
        )
    )

    chunk_count = len(contents)
    for chunk_index, content in enumerate(contents):
        result = await asyncio.to_thread(embed, content)
        content_hash = hashlib.sha256(content.encode()).hexdigest()

        record = CvEmbeddingModel(
            id=uuid4(),
            cv_id=input.cv_id,
            embedding_type=EmbeddingType.PROJECT,
            chunk_index=chunk_index,
            chunk_count=chunk_count,
            content=content,
            content_hash=content_hash,
            embedding=result.vector,
            embedding_model=result.model,
            embedding_dim=result.dim,
        )
        session.add(record)

    await session.flush()

    logger.info(
        'cv_id=%s saved %d project embedding(s)',
        input.cv_id,
        chunk_count,
    )
