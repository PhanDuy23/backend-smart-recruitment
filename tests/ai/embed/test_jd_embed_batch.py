"""Tests cho embed_jd_batch."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from modules.ai.embed.dto.embed_result import EmbedResultDTO
from modules.ai.embed.dto.jd_embed_input import JdEmbedInputDTO
from modules.ai.embed.service.jd_embed_batch import embed_jd_batch

JD_ID = uuid.uuid4()
_FAKE = EmbedResultDTO(vector=[0.1] * 1024, model='BAAI/bge-m3', dim=1024)


@pytest.mark.asyncio
async def test_single_embed_batch_call_for_jd_sections() -> None:
    inp = JdEmbedInputDTO(
        jd_id=JD_ID,
        role='Backend Dev',
        level='Middle',
        skills=['Python'],
        description='Build APIs',
        required_experience='Senior backend',
        min_experience_months=36,
    )
    session = AsyncMock()
    empty = MagicMock()
    empty.all.return_value = []
    session.execute = AsyncMock(return_value=empty)
    session.add = MagicMock()
    session.flush = AsyncMock()

    with patch(
        'modules.ai.embed.service.jd_embed_batch.asyncio.to_thread',
        new_callable=AsyncMock,
    ) as mock_thread:
        mock_thread.return_value = [_FAKE, _FAKE, _FAKE]

        await embed_jd_batch(inp, session)

        mock_thread.assert_awaited_once()
        texts = mock_thread.call_args.args[1]
        assert len(texts) == 3
        assert texts[0].startswith('Kỹ năng yêu cầu:')
        assert 'Vị trí: Backend Dev' in texts[1]
        assert 'Senior backend' in texts[2]

    assert session.add.call_count == 3