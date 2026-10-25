"""Tests cho service/skill_embed.py."""

from __future__ import annotations

import hashlib
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from modules.ai.embed.dto.embed_result import EmbedResultDTO
from modules.ai.embed.dto.skill import SkillEmbedInputDTO
from modules.ai.embed.dto.skills import SkillsEmbedInputDTO
from modules.ai.embed.persistence.entity.enums import EmbeddingType
from modules.ai.embed.service.skill_embed import _validate, embed_skills

CV_ID = uuid.uuid4()

FAKE_VECTOR = [0.1] * 1024
FAKE_RESULT = EmbedResultDTO(vector=FAKE_VECTOR, model='BAAI/bge-m3', dim=1024)


def _make_input(
    skills: list[SkillEmbedInputDTO] | None = None,
) -> SkillsEmbedInputDTO:
    if skills is None:
        skills = [
            SkillEmbedInputDTO(name='Python', months_of_experience=24),
            SkillEmbedInputDTO(name='FastAPI'),
        ]
    return SkillsEmbedInputDTO(cv_id=CV_ID, skills=skills)


def _make_session() -> AsyncMock:
    session = AsyncMock()
    session.execute = AsyncMock()
    session.flush = AsyncMock()
    session.add = MagicMock()
    return session


class TestValidateSkills:
    def test_joins_names_with_prefix(self) -> None:
        result = _validate(_make_input())
        assert result == 'có kinh nghiệm Python, FastAPI'

    def test_skips_blank_names(self) -> None:
        skills = [
            SkillEmbedInputDTO(name='  '),
            SkillEmbedInputDTO(name='Docker'),
        ]
        result = _validate(_make_input(skills))
        assert result == 'có kinh nghiệm Docker'

    def test_empty_list_returns_none(self) -> None:
        assert _validate(_make_input([])) is None


class TestEmbedSkills:
    @pytest.mark.asyncio
    async def test_skip_when_no_skill_names(self) -> None:
        inp = _make_input([])
        session = _make_session()

        with patch('modules.ai.embed.service.skill_embed.embed') as mock_embed:
            await embed_skills(inp, session)

        mock_embed.assert_not_called()
        session.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_calls_embed_with_combined_text(self) -> None:
        inp = _make_input()
        session = _make_session()

        with patch(
            'modules.ai.embed.service.skill_embed.embed', return_value=FAKE_RESULT
        ) as mock_embed:
            await embed_skills(inp, session)

        mock_embed.assert_called_once_with('có kinh nghiệm Python, FastAPI')

    @pytest.mark.asyncio
    async def test_model_added_with_skills_type(self) -> None:
        content = 'có kinh nghiệm Python, FastAPI'
        inp = _make_input()
        session = _make_session()
        added_records: list = []
        session.add = lambda record: added_records.append(record)

        with patch(
            'modules.ai.embed.service.skill_embed.embed', return_value=FAKE_RESULT
        ):
            await embed_skills(inp, session)

        record = added_records[0]
        assert record.cv_id == CV_ID
        assert record.embedding_type == EmbeddingType.SKILLS
        assert record.content == content
        assert record.content_hash == hashlib.sha256(content.encode()).hexdigest()
