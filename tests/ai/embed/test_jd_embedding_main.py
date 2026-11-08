"""Tests cho jd_embedding_main.embedding_jd()."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from modules.ai.embed.dto.jd_embed_input import JdEmbedInputDTO
from modules.ai.embed.jd_embedding_main import embedding_jd

JD_ID = uuid.uuid4()


@pytest.mark.asyncio
async def test_embedding_jd_calls_embed_jd_batch() -> None:
    inp = JdEmbedInputDTO(
        jd_id=JD_ID,
        skills=['Python', 'FastAPI'],
        description='Backend role',
        required_experience='2+ years',
        min_experience_months=24,
    )
    session = AsyncMock()
    session.commit = AsyncMock()
    connection = MagicMock()
    connection.async_sessionmaker.return_value.__aenter__ = AsyncMock(
        return_value=session
    )
    connection.async_sessionmaker.return_value.__aexit__ = AsyncMock(
        return_value=False
    )

    with patch(
        'modules.ai.embed.jd_embedding_main.embed_jd_batch', new_callable=AsyncMock
    ) as mock_batch:
        await embedding_jd(inp, connection)

    mock_batch.assert_awaited_once_with(inp, session)
    session.commit.assert_awaited_once()
