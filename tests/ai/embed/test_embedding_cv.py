"""Tests cho embeding_main.embedding_cv()."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from modules.ai.embed.dto.cv_embed_input import CvEmbedInputDTO
from modules.ai.embed.dto.profile import ProfileEmbedInputDTO
from modules.ai.embed.dto.project import ProjectEmbedInputDTO
from modules.ai.embed.dto.skill import SkillEmbedInputDTO
from modules.ai.embed.embeding_main import embedding_cv

CV_ID = uuid.uuid4()


def _make_input(
    summary: str | None = None,
    skills: list[SkillEmbedInputDTO] | None = None,
    projects: list[ProjectEmbedInputDTO] | None = None,
) -> CvEmbedInputDTO:
    return CvEmbedInputDTO(
        cv_id=CV_ID,
        summary=summary,
        profile=ProfileEmbedInputDTO(summary=summary),
        skills=skills or [],
        projects=projects or [],
    )


def _make_session() -> AsyncMock:
    session = AsyncMock()
    session.commit = AsyncMock()
    return session


def _make_connection(session):
    connection = MagicMock()
    connection.async_sessionmaker.return_value.__aenter__ = AsyncMock(
        return_value=session
    )
    connection.async_sessionmaker.return_value.__aexit__ = AsyncMock(return_value=False)
    return connection


class TestEmbeddingCv:
    @pytest.mark.asyncio
    async def test_calls_embed_cv_batch(self) -> None:
        inp = _make_input(summary='Experienced backend developer')
        session = _make_session()

        with patch(
            'modules.ai.embed.embeding_main.embed_cv_batch', new_callable=AsyncMock
        ) as mock_batch:
            await embedding_cv(inp, _make_connection(session))

        mock_batch.assert_awaited_once_with(inp, session)

    @pytest.mark.asyncio
    async def test_commit_called_after_pipeline(self) -> None:
        inp = _make_input(summary='Senior dev')
        session = _make_session()

        with patch(
            'modules.ai.embed.embeding_main.embed_cv_batch', new_callable=AsyncMock
        ):
            await embedding_cv(inp, _make_connection(session))

        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_commit_called_even_when_sections_empty(self) -> None:
        inp = _make_input(summary=None)
        session = _make_session()

        with patch(
            'modules.ai.embed.embeding_main.embed_cv_batch', new_callable=AsyncMock
        ):
            await embedding_cv(inp, _make_connection(session))

        session.commit.assert_awaited_once()
