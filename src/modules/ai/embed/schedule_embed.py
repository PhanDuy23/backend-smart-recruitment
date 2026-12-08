"""Lên lịch embedding sau response HTTP (BackgroundTasks hoặc asyncio task)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from sqlactive import DBConnection

from modules.ai.embed.dto.cv_embed_input import CvEmbedInputDTO
from modules.ai.embed.dto.jd_embed_input import JdEmbedInputDTO
from modules.ai.embed.embeding_main import embedding_cv
from modules.ai.embed.jd_embedding_main import embedding_jd
from modules.cv.application.services.cv_processing_state import (
    format_error_reason,
    persist_cv_error_reason,
    persist_cv_processing_state,
)
from modules.cv.domain.enums import CvProcessingStatus, CvStatus

logger = logging.getLogger(__name__)


async def _run_embedding_cv(conn: DBConnection, inp: CvEmbedInputDTO) -> None:
    try:
        await embedding_cv(inp, conn)
    except Exception as exc:
        reason = format_error_reason(exc)
        logger.warning(
            'CV embedding background failed; search vectors may be stale',
            exc_info=True,
            extra={'cv_id': str(inp.cv_id), 'error_reason': reason},
        )
        try:
            await persist_cv_error_reason(conn, inp.cv_id, reason)
        except Exception:
            logger.exception(
                'Could not persist CV embedding failure reason',
                extra={'cv_id': str(inp.cv_id)},
            )
        return
    try:
        await persist_cv_processing_state(
            conn,
            inp.cv_id,
            processing_status=CvProcessingStatus.COMPLETED,
            error_reason=None,
            business_status=CvStatus.ACTIVE,
        )
    except Exception:
        logger.exception(
            'Could not mark CV completed after embedding',
            extra={'cv_id': str(inp.cv_id)},
        )


async def _run_embedding_jd(conn: DBConnection, inp: JdEmbedInputDTO) -> None:
    try:
        await embedding_jd(inp, conn)
    except Exception:
        logger.warning(
            'JD embedding background failed; vectors may be stale',
            exc_info=True,
            extra={'jd_id': str(inp.jd_id)},
        )


def schedule_embedding_cv(
    conn: DBConnection,
    inp: CvEmbedInputDTO,
    *,
    background_tasks: Any | None = None,
) -> None:
    """Không await — gọi sau khi use case đã sẵn sàng trả response."""
    if background_tasks is not None:
        background_tasks.add_task(_run_embedding_cv, conn, inp)
    else:
        asyncio.create_task(_run_embedding_cv(conn, inp))


def schedule_embedding_jd(
    conn: DBConnection,
    inp: JdEmbedInputDTO,
    *,
    background_tasks: Any | None = None,
) -> None:
    if background_tasks is not None:
        background_tasks.add_task(_run_embedding_jd, conn, inp)
    else:
        asyncio.create_task(_run_embedding_jd(conn, inp))