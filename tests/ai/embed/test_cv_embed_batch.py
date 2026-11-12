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
from modules.ai.embed.service.cv_embed_batch import embed_cv_batch

CV_ID = uuid.uuid4()
_FAKE = EmbedResultDTO(vector=[0.1] * 1024, model='BAAI/bge-m3', dim=1024)


@pytest.mark.asyncio
async def test_single_embed_batch_call_for_all_sections() -> None:
    inp = CvEmbedInputDTO(
        cv_id=CV_ID,
        summary='Backend developer',
        profile=ProfileEmbedInputDTO(summary='Backend developer'),
        skills=[SkillEmbedInputDTO(name='Python')],
        projects=[ProjectEmbedInputDTO(name='Shop'), ProjectEmbedInputDTO(name='CRM')],
    )
    session = AsyncMock()
    session.execute = AsyncMock()
    session.add = MagicMock()
    session.flush = AsyncMock()

    with patch(
        'modules.ai.embed.service.cv_embed_batch.asyncio.to_thread',
        new_callable=AsyncMock,
    ) as mock_thread:
        mock_thread.return_value = [_FAKE, _FAKE, _FAKE, _FAKE]

        await embed_cv_batch(inp, session)

        mock_thread.assert_awaited_once()
        texts = mock_thread.call_args.args[1]
        assert len(texts) == 4
        assert texts[0] == 'Backend developer'
        assert 'Python' in texts[1]
        assert texts[2].endswith('Shop')
        assert texts[3].endswith('CRM')

    assert session.add.call_count == 4
