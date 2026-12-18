"""Validate recruitment session before manual CV upload."""

from datetime import UTC, datetime
from uuid import UUID

from sqlactive import DBConnection
from sqlalchemy import select

from modules.recruitment_sessions.models import JobDescriptionModel, RecruitmentSessionModel
from modules.users.domain.enums import Role
from modules.users.infrastructure.persistence.models.orm import UserModel


class ManualUploadSessionError(Exception):
    def __init__(self, message: str, status_code: int = 409) -> None:
        super().__init__(message)
        self.status_code = status_code


async def ensure_session_accepts_manual_upload(
    conn: DBConnection, session_id: UUID, *, actor_id: UUID | None
) -> RecruitmentSessionModel:
    async with conn.async_sessionmaker() as session:
        row = (
            await session.execute(
                select(RecruitmentSessionModel, JobDescriptionModel.status)
                .join(
                    JobDescriptionModel,
                    JobDescriptionModel.id == RecruitmentSessionModel.jd_id,
                )
                .where(RecruitmentSessionModel.id == session_id)
            )
        ).first()
        if row is None:
            raise ManualUploadSessionError(
                'Không tìm thấy phiên tuyển dụng.', 404
            )
        recruitment, jd_status = row
        deadline = recruitment.application_deadline
        if deadline and deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=UTC)
        if recruitment.status != 'OPEN':
            raise ManualUploadSessionError(
                'Phiên tuyển dụng không còn mở để nhận hồ sơ.', 409
            )
        if jd_status not in ('APPROVED', 'COMPLETED'):
            raise ManualUploadSessionError(
                'JD chưa sẵn sàng nhận hồ sơ cho phiên này.', 409
            )
        if deadline and deadline <= datetime.now(UTC):
            raise ManualUploadSessionError('Phiên đã hết hạn nhận hồ sơ.', 409)
        hr = (
            await session.get(UserModel, recruitment.assigned_hr_id)
            if recruitment.assigned_hr_id
            else None
        )
        if (
            hr is None
            or hr.role != Role.HR
            or not hr.is_active
            or hr.deleted_at is not None
        ):
            raise ManualUploadSessionError(
                'Phiên chưa có HR phụ trách hợp lệ.', 409
            )
        if actor_id != hr.id:
            actor = await session.get(UserModel, actor_id) if actor_id else None
            if actor is None or actor.role == Role.HR:
                message = 'Bạn không phụ trách phiên tuyển dụng này.'
                raise ManualUploadSessionError(message, 403)
        return recruitment
