"""Tests cho service/project_embed.py."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from modules.ai.embed.dto.embed_result import EmbedResultDTO
from modules.ai.embed.dto.project import ProjectEmbedInputDTO
from modules.ai.embed.dto.projects import ProjectsEmbedInputDTO
from modules.ai.embed.persistence.entity.enums import EmbeddingType
from modules.ai.embed.service.project_embed import (
    _validate_project,
    _validate_projects,
    embed_projects,
)

CV_ID = uuid.uuid4()

FAKE_VECTOR = [0.1] * 1024
FAKE_RESULT = EmbedResultDTO(vector=FAKE_VECTOR, model='BAAI/bge-m3', dim=1024)


def _make_input(
    projects: list[ProjectEmbedInputDTO] | None = None,
) -> ProjectsEmbedInputDTO:
    if projects is None:
        projects = [
            ProjectEmbedInputDTO(name='E-commerce'),
            ProjectEmbedInputDTO(name='CRM Portal'),
        ]
    return ProjectsEmbedInputDTO(cv_id=CV_ID, projects=projects)


def _make_session() -> AsyncMock:
    session = AsyncMock()
    session.execute = AsyncMock()
    session.flush = AsyncMock()
    session.add = MagicMock()
    return session


class TestValidateProject:
    def test_prefix_and_name(self) -> None:
        assert _validate_project(ProjectEmbedInputDTO(name='HR System')) == (
            'có kinh nghiệm làm dự án HR System'
        )

    def test_blank_name_returns_none(self) -> None:
        assert _validate_project(ProjectEmbedInputDTO(name='   ')) is None


class TestValidateProjects:
    def test_returns_one_string_per_project(self) -> None:
        contents = _validate_projects(_make_input().projects)
        assert contents == [
            'có kinh nghiệm làm dự án E-commerce',
            'có kinh nghiệm làm dự án CRM Portal',
        ]


class TestEmbedProjects:
    @pytest.mark.asyncio
    async def test_skip_when_no_projects(self) -> None:
        inp = _make_input([])
        session = _make_session()

        with patch('modules.ai.embed.service.project_embed.embed') as mock_embed:
            await embed_projects(inp, session)

        mock_embed.assert_not_called()

    @pytest.mark.asyncio
    async def test_one_vector_per_project(self) -> None:
        inp = _make_input()
        session = _make_session()
        added: list = []
        session.add = lambda record: added.append(record)

        with patch(
            'modules.ai.embed.service.project_embed.embed', return_value=FAKE_RESULT
        ) as mock_embed:
            await embed_projects(inp, session)

        assert mock_embed.call_count == 2
        assert len(added) == 2
        assert added[0].embedding_type == EmbeddingType.PROJECT
        assert added[0].chunk_index == 0
        assert added[0].chunk_count == 2
        assert added[1].chunk_index == 1
        assert added[1].content == 'có kinh nghiệm làm dự án CRM Portal'
