"""Persist CV processing_status / error_reason without loading full aggregates."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import update
from sqlactive import DBConnection

from modules.cv.domain.enums import CvProcessingStatus, CvStatus
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.cv.infrastructure.persistence.models.tables.cv_file import CvFileModel

ERROR_REASON_MAX_LEN = 2000


def format_error_reason(exc: BaseException) -> str:
    message = str(exc).strip() or type(exc).__name__
    if len(message) > ERROR_REASON_MAX_LEN:
        return message[: ERROR_REASON_MAX_LEN - 3] + '...'
    return message


async def persist_cv_error_reason(
    conn: DBConnection,
    cv_id: UUID,
    error_reason: str | None,
) -> None:
    """Cập nhật lý do lỗi (vd. embedding nền) mà không đổi processing_status."""
    reason: str | None = None
    if error_reason is not None:
        trimmed = error_reason.strip()
        if trimmed:
            reason = (
                trimmed[: ERROR_REASON_MAX_LEN - 3] + '...'
                if len(trimmed) > ERROR_REASON_MAX_LEN
                else trimmed
            )

    async with conn.async_sessionmaker() as session, session.begin():
        await session.execute(
            update(CvModel)
            .where(CvModel.id == cv_id)
            .values(error_reason=reason)
        )


async def persist_cv_processing_state(
    conn: DBConnection,
    cv_id: UUID,
    *,
    processing_status: CvProcessingStatus,
    error_reason: str | None = None,
    business_status: CvStatus | None = None,
    sync_files: bool = True,
) -> None:
    reason: str | None = None
    if error_reason is not None:
        trimmed = error_reason.strip()
        if trimmed:
            reason = (
                trimmed[: ERROR_REASON_MAX_LEN - 3] + '...'
                if len(trimmed) > ERROR_REASON_MAX_LEN
                else trimmed
            )

    cv_values: dict = {
        'processing_status': processing_status,
        'error_reason': reason,
    }
    if business_status is not None:
        cv_values['status'] = business_status

    async with conn.async_sessionmaker() as session, session.begin():
        await session.execute(
            update(CvModel).where(CvModel.id == cv_id).values(**cv_values)
        )
        if sync_files:
            await session.execute(
                update(CvFileModel)
                .where(CvFileModel.cv_id == cv_id)
                .values(processing_status=processing_status)
            )