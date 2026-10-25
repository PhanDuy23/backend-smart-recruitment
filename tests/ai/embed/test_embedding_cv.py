"""Tests cho embeding_main.embedding_cv().

Coverage:
  - Gọi embed_summary() khi input.summary có giá trị
  - Bỏ qua embed_summary() khi input.summary là None hoặc rỗng
  - session.commit() luôn được gọi sau pipeline
  - session.commit() được gọi dù summary bị skip
"""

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


# ── embedding_cv() ─────────────────────────────────────────────────────────────


class TestEmbeddingCv:
    @pytest.mark.asyncio
    async def test_calls_embed_summary_when_summary_present(self) -> None:
        inp = _make_input(summary='Experienced backend developer')
        session = _make_session()

        with patch(
            'modules.ai.embed.embeding_main.embed_summary', new_callable=AsyncMock
        ) as mock_summary:
            await embedding_cv(inp, _make_connection(session))

        mock_summary.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_embed_summary_receives_correct_dto(self) -> None:
        """SummaryEmbedInputDTO được tạo với đúng cv_id, summary."""
        inp = _make_input(summary='Python senior developer')
        session = _make_session()

        with patch(
            'modules.ai.embed.embeding_main.embed_summary', new_callable=AsyncMock
        ) as mock_summary:
            await embedding_cv(inp, _make_connection(session))

        call_args = mock_summary.call_args
        summary_dto = call_args.args[0]

        assert summary_dto.cv_id == CV_ID
        assert summary_dto.summary == 'Python senior developer'

    @pytest.mark.asyncio
    async def test_skips_embed_summary_when_summary_none(self) -> None:
        inp = _make_input(summary=None)
        session = _make_session()

        with patch(
            'modules.ai.embed.embeding_main.embed_summary', new_callable=AsyncMock
        ) as mock_summary:
            await embedding_cv(inp, _make_connection(session))

        mock_summary.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_skips_embed_summary_when_summary_empty(self) -> None:
        inp = _make_input(summary='')
        session = _make_session()

        with patch(
            'modules.ai.embed.embeding_main.embed_summary', new_callable=AsyncMock
        ) as mock_summary:
            await embedding_cv(inp, _make_connection(session))

        mock_summary.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_commit_called_after_pipeline(self) -> None:
        """session.commit() luôn được gọi ở cuối dù có summary hay không."""
        inp = _make_input(summary='Senior dev')
        session = _make_session()

        with patch(
            'modules.ai.embed.embeding_main.embed_summary', new_callable=AsyncMock
        ):
            await embedding_cv(inp, _make_connection(session))

        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_calls_embed_skills_when_skills_present(self) -> None:
        inp = _make_input(
            skills=[SkillEmbedInputDTO(name='Python'), SkillEmbedInputDTO(name='SQL')],
        )
        session = _make_session()

        with (
            patch(
                'modules.ai.embed.embeding_main.embed_summary', new_callable=AsyncMock
            ),
            patch(
                'modules.ai.embed.embeding_main.embed_skills', new_callable=AsyncMock
            ) as mock_skills,
        ):
            await embedding_cv(inp, _make_connection(session))

        mock_skills.assert_awaited_once()
        skills_dto = mock_skills.call_args.args[0]
        assert skills_dto.cv_id == CV_ID
        assert len(skills_dto.skills) == 2

    @pytest.mark.asyncio
    async def test_skips_embed_skills_when_skills_empty(self) -> None:
        inp = _make_input(skills=[])
        session = _make_session()

        with patch(
            'modules.ai.embed.embeding_main.embed_skills', new_callable=AsyncMock
        ) as mock_skills:
            await embedding_cv(inp, _make_connection(session))

        mock_skills.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_calls_embed_projects_when_projects_present(self) -> None:
        inp = _make_input(
            projects=[ProjectEmbedInputDTO(name='Shop App')],
        )
        session = _make_session()

        with (
            patch(
                'modules.ai.embed.embeding_main.embed_summary', new_callable=AsyncMock
            ),
            patch(
                'modules.ai.embed.embeding_main.embed_skills', new_callable=AsyncMock
            ),
            patch(
                'modules.ai.embed.embeding_main.embed_projects',
                new_callable=AsyncMock,
            ) as mock_projects,
        ):
            await embedding_cv(inp, _make_connection(session))

        mock_projects.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_commit_called_even_when_no_summary(self) -> None:
        inp = _make_input(summary=None)
        session = _make_session()

        with patch(
            'modules.ai.embed.embeding_main.embed_summary', new_callable=AsyncMock
        ):
            await embedding_cv(inp, _make_connection(session))

        session.commit.assert_awaited_once()
