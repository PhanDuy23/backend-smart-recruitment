"""Tests schedule_embedding_* (không chạy BGE)."""

from __future__ import annotations

import uuid
from unittest.mock import MagicMock

import pytest

from modules.ai.embed.dto.cv_embed_input import CvEmbedInputDTO
from modules.ai.embed.dto.jd_embed_input import JdEmbedInputDTO
from modules.ai.embed.schedule_embed import schedule_embedding_cv, schedule_embedding_jd

CV_ID = uuid.uuid4()
JD_ID = uuid.uuid4()


@pytest.mark.asyncio
async def test_schedule_cv_uses_background_tasks(monkeypatch: pytest.MonkeyPatch) -> None:
    bg = MagicMock()
    inp = CvEmbedInputDTO(cv_id=CV_ID)
    conn = MagicMock()

    schedule_embedding_cv(conn, inp, background_tasks=bg)

    bg.add_task.assert_called_once()
    assert bg.add_task.call_args.args[0].__name__ == '_run_embedding_cv'


@pytest.mark.asyncio
async def test_schedule_jd_uses_background_tasks() -> None:
    bg = MagicMock()
    inp = JdEmbedInputDTO(jd_id=JD_ID)
    conn = MagicMock()

    schedule_embedding_jd(conn, inp, background_tasks=bg)

    bg.add_task.assert_called_once()