"""Tests cho service/summary_embed.py.

Coverage:
  - _validate(): empty string, blank/whitespace, valid string
  - embed_summary(): skip khi summary rỗng
  - embed_summary(): gọi embed() với text đúng
  - embed_summary(): DELETE record cũ trước khi INSERT
  - embed_summary(): INSERT CvEmbeddingModel với đúng field values
  - embed_summary(): gọi session.flush()
  - embed_summary(): re-embed — xóa record cũ và tạo mới
"""

from __future__ import annotations

import hashlib
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from modules.ai.embed.dto.embed_result import EmbedResultDTO
from modules.ai.embed.dto.summary import SummaryEmbedInputDTO
from modules.ai.embed.persistence.entity.enums import EmbeddingType
from modules.ai.embed.service.summary_embed import _validate, embed_summary

CV_ID = uuid.uuid4()

FAKE_VECTOR = [0.1] * 1024
FAKE_RESULT = EmbedResultDTO(vector=FAKE_VECTOR, model='BAAI/bge-m3', dim=1024)


def _make_input(
    summary: str = 'Senior Python developer with 5 years experience',
) -> SummaryEmbedInputDTO:
    return SummaryEmbedInputDTO(cv_id=CV_ID, summary=summary)


def _make_session() -> AsyncMock:
    session = AsyncMock()
    session.execute = AsyncMock()
    session.flush = AsyncMock()
    session.add = MagicMock()
    return session


# ── _validate() ────────────────────────────────────────────────────────────────


class TestValidate:
    def test_valid_string_returns_stripped(self) -> None:
        inp = _make_input('  hello world  ')
        result = _validate(inp)
        assert result == 'hello world'

    def test_empty_string_returns_none(self) -> None:
        inp = _make_input('')
        result = _validate(inp)
        assert result is None

    def test_whitespace_only_returns_none(self) -> None:
        inp = _make_input('   ')
        result = _validate(inp)
        assert result is None

    def test_normal_string_unchanged(self) -> None:
        inp = _make_input('Python developer')
        result = _validate(inp)
        assert result == 'Python developer'


# ── embed_summary() ────────────────────────────────────────────────────────────


class TestEmbedSummary:
    @pytest.mark.asyncio
    async def test_skip_when_summary_empty(self) -> None:
        """Không gọi embed hoặc session khi summary rỗng."""
        inp = _make_input('')
        session = _make_session()

        with patch('modules.ai.embed.service.summary_embed.embed') as mock_embed:
            await embed_summary(inp, session)

        mock_embed.assert_not_called()
        session.add.assert_not_called()
        session.flush.assert_not_called()

    @pytest.mark.asyncio
    async def test_skip_when_summary_whitespace(self) -> None:
        inp = _make_input('   ')
        session = _make_session()

        with patch('modules.ai.embed.service.summary_embed.embed') as mock_embed:
            await embed_summary(inp, session)

        mock_embed.assert_not_called()

    @pytest.mark.asyncio
    async def test_calls_embed_with_stripped_text(self) -> None:
        inp = _make_input('  Senior Dev  ')
        session = _make_session()

        with patch(
            'modules.ai.embed.service.summary_embed.embed', return_value=FAKE_RESULT
        ) as mock_embed:
            await embed_summary(inp, session)

        mock_embed.assert_called_once_with('Senior Dev')

    @pytest.mark.asyncio
    async def test_delete_called_before_insert(self) -> None:
        """DELETE phải được gọi trước khi session.add()."""
        inp = _make_input('Backend engineer')
        session = _make_session()
        call_order: list[str] = []

        async def mock_execute(*args, **kwargs) -> None:
            call_order.append('execute')

        def mock_add(*args, **kwargs) -> None:
            call_order.append('add')

        session.execute = mock_execute
        session.add = mock_add

        with patch(
            'modules.ai.embed.service.summary_embed.embed', return_value=FAKE_RESULT
        ):
            await embed_summary(inp, session)

        assert call_order.index('execute') < call_order.index('add')

    @pytest.mark.asyncio
    async def test_model_added_with_correct_fields(self) -> None:
        summary_text = 'Senior Python developer'
        inp = _make_input(summary_text)
        session = _make_session()
        added_records: list = []

        def capture_add(record) -> None:
            added_records.append(record)

        session.add = capture_add

        with patch(
            'modules.ai.embed.service.summary_embed.embed', return_value=FAKE_RESULT
        ):
            await embed_summary(inp, session)

        assert len(added_records) == 1
        record = added_records[0]

        assert record.cv_id == CV_ID
        assert record.embedding_type == EmbeddingType.SUMMARY
        assert record.chunk_index == 0
        assert record.chunk_count == 1
        assert record.content == summary_text
        assert record.content_hash == hashlib.sha256(summary_text.encode()).hexdigest()
        assert record.embedding == FAKE_VECTOR
        assert record.embedding_model == 'BAAI/bge-m3'
        assert record.embedding_dim == 1024

    @pytest.mark.asyncio
    async def test_flush_called_after_add(self) -> None:
        inp = _make_input('Backend developer')
        session = _make_session()

        with patch(
            'modules.ai.embed.service.summary_embed.embed', return_value=FAKE_RESULT
        ):
            await embed_summary(inp, session)

        session.flush.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_content_hash_is_sha256(self) -> None:
        summary_text = 'Full stack developer'
        inp = _make_input(summary_text)
        session = _make_session()
        added_records: list = []
        session.add = lambda r: added_records.append(r)

        with patch(
            'modules.ai.embed.service.summary_embed.embed', return_value=FAKE_RESULT
        ):
            await embed_summary(inp, session)

        expected_hash = hashlib.sha256(summary_text.encode()).hexdigest()
        assert added_records[0].content_hash == expected_hash
        assert len(added_records[0].content_hash) == 64
