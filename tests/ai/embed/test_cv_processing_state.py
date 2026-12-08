"""Tests persist CV processing / error_reason helpers."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from modules.ai.embed.dto.cv_embed_input import CvEmbedInputDTO
from modules.ai.embed.schedule_embed import _run_embedding_cv
from modules.cv.application.services.cv_processing_state import format_error_reason
from modules.cv.domain.enums import CvProcessingStatus, CvStatus


def test_format_error_reason_truncates() -> None:
    long = 'x' * 3000
    assert len(format_error_reason(ValueError(long))) == 2000


@pytest.mark.asyncio
async def test_run_embedding_cv_persists_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    cv_id = uuid.uuid4()
    conn = MagicMock()
    persist = AsyncMock()
    monkeypatch.setattr(
        'modules.ai.embed.schedule_embed.embedding_cv',
        AsyncMock(side_effect=RuntimeError('model offline')),
    )
    monkeypatch.setattr(
        'modules.ai.embed.schedule_embed.persist_cv_error_reason', persist
    )

    await _run_embedding_cv(conn, CvEmbedInputDTO(cv_id=cv_id))

    persist.assert_awaited_once_with(conn, cv_id, 'model offline')


@pytest.mark.asyncio
async def test_run_embedding_cv_marks_completed_on_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cv_id = uuid.uuid4()
    conn = MagicMock()
    persist = AsyncMock()
    monkeypatch.setattr(
        'modules.ai.embed.schedule_embed.embedding_cv', AsyncMock()
    )
    monkeypatch.setattr(
        'modules.ai.embed.schedule_embed.persist_cv_processing_state', persist
    )

    await _run_embedding_cv(conn, CvEmbedInputDTO(cv_id=cv_id))

    persist.assert_awaited_once_with(
        conn,
        cv_id,
        processing_status=CvProcessingStatus.COMPLETED,
        error_reason=None,
        business_status=CvStatus.ACTIVE,
    )