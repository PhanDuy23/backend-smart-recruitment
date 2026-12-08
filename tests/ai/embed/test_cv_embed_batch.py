"""Tests cho service embed_cv_batch (một lần encode nhiều section)."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from modules.ai.embed.dto.cv_embed_input import CvEmbedInputDTO
from modules.ai.embed.dto.embed_result import EmbedResultDTO
from modules.ai.embed.dto.profile import ProfileEmbedInputDTO
from modules.ai.embed.dto.project import ProjectEmbedInputDTO
from modules.ai.embed.dto.skill import SkillEmbedInputDTO
from modules.ai.embed.persistence.entity.enums import EmbeddingType
from modules.ai.embed.service.cv_embed_batch import embed_cv_batch

CV_ID = uuid.uuid4()
_FAKE = EmbedResultDTO(vector=[0.1] * 1024, model='BAAI/bge-m3', dim=1024)


def _session_with_no_existing_rows() -> AsyncMock:
    session = AsyncMock()
    empty = MagicMock()
    empty.all.return_value = []
    session.execute = AsyncMock(return_value=empty)
    session.add = MagicMock()
    session.flush = AsyncMock()
    return session


@pytest.mark.asyncio
async def test_single_embed_batch_call_for_sections() -> None:
    inp = CvEmbedInputDTO(
        cv_id=CV_ID,
        profile=ProfileEmbedInputDTO(
            title='Backend Developer',
            summary='Backend developer',
        ),
        skills=[SkillEmbedInputDTO(name='Python', canonical='python')],
        projects=[ProjectEmbedInputDTO(name='Shop'), ProjectEmbedInputDTO(name='CRM')],
    )
    session = _session_with_no_existing_rows()

    with patch(
        'modules.ai.embed.service.cv_embed_batch.asyncio.to_thread',
        new_callable=AsyncMock,
    ) as mock_thread:
        mock_thread.return_value = [_FAKE] * 4

        await embed_cv_batch(inp, session)

        mock_thread.assert_awaited_once()
        texts = mock_thread.call_args.args[1]
        assert len(texts) == 4
        assert 'Vị trí: Backend Developer' in texts[0]
        assert texts[1].startswith('Kỹ năng:')
        assert 'python' in texts[1]
        assert 'Dự án: Shop' in texts[2]
        assert 'Dự án: CRM' in texts[3]

    assert session.add.call_count == 4
    types = [call.args[0].embedding_type for call in session.add.call_args_list]
    assert EmbeddingType.PROFILE in types
    assert EmbeddingType.PROJECT in types
    assert EmbeddingType.SUMMARY not in types


@pytest.mark.asyncio
async def test_skips_encode_when_all_types_unchanged() -> None:
    inp = CvEmbedInputDTO(
        cv_id=CV_ID,
        profile=ProfileEmbedInputDTO(title='Backend Developer', summary='Same'),
        skills=[SkillEmbedInputDTO(name='Python', canonical='python')],
    )
    from modules.ai.embed.text.cv import format_profile, format_skills
    from modules.ai.embed.persistence.entity.cv_embedding_model import CvEmbeddingModel

    profile_hash = CvEmbeddingModel.hash_content(
        format_profile(inp.profile) or ''
    )
    skills_hash = CvEmbeddingModel.hash_content(
        format_skills(inp.skills, set()) or ''
    )

    rows = [
        (EmbeddingType.PROFILE, 0, profile_hash),
        (EmbeddingType.SKILLS, 0, skills_hash),
    ]
    session = AsyncMock()
    load_result = MagicMock()
    load_result.all.return_value = rows
    session.execute = AsyncMock(return_value=load_result)
    session.flush = AsyncMock()

    with patch(
        'modules.ai.embed.service.cv_embed_batch.asyncio.to_thread',
        new_callable=AsyncMock,
    ) as mock_thread:
        await embed_cv_batch(inp, session)
        mock_thread.assert_not_awaited()

    session.add.assert_not_called()