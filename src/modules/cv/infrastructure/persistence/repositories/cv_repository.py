from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from odata_v4_query import ODataQueryOptions
from sqlalchemy import select

from modules.cv.domain.entities.cv import Cv
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.notifications.events import notify_cv_change
from shared.infrastructure.persistence.repositories.sqlactive import (
    SQLActiveRepository,
)


class SQLCvRepository(SQLActiveRepository[Cv, CvModel], CvRepositoryABC):
    @property
    def model_class(self) -> type[CvModel]:
        return CvModel

    async def update(self, entity: Cv, **_kwargs: Any) -> Cv | None:
        async with self._conn.async_sessionmaker() as session, session.begin():
            model = (
                await session.execute(
                    select(CvModel).where(CvModel.id == entity.id).with_for_update()
                )
            ).scalar_one_or_none()
            if model is None:
                return None
            previous_schedule, previous_status = model.interview_schedule, model.status
            self._apply_update(model, entity)
            if previous_schedule != model.interview_schedule:
                action = (
                    'CREATED'
                    if not previous_schedule
                    else ('CANCELLED' if not model.interview_schedule else 'UPDATED')
                )
                await notify_cv_change(
                    session,
                    model,
                    entity.updated_by,
                    'INTERVIEW_' + action,
                    {
                        'CREATED': 'Có lịch phỏng vấn mới',
                        'UPDATED': 'Lịch phỏng vấn đã thay đổi',
                        'CANCELLED': 'Lịch phỏng vấn đã được xóa',
                    }[action],
                )
            if previous_status != model.status and model.status in (
                'cv_passed',
                'cv_failed',
                'interview_passed',
                'interview_failed',
            ):
                await notify_cv_change(
                    session,
                    model,
                    entity.updated_by,
                    'CV_STATUS_CHANGED',
                    'Kết quả tuyển dụng đã cập nhật',
                    metadata={'status': str(model.status)},
                )
            await session.flush()
            await session.refresh(model)
            return model.to_entity()

    def _apply_update(self, model: CvModel, entity: Cv) -> None:  # type: ignore[override]
        model.candidate_id = entity.candidate_id
        model.recruitment_session_id = entity.recruitment_session_id
        model.title = entity.title
        model.summary = entity.summary
        model.note = entity.note
        model.interview_schedule = entity.interview_schedule
        model.total_months_of_experience = entity.total_months_of_experience
        model.expected_salary = entity.expected_salary
        model.currency = entity.currency
        model.available_from = (
            datetime.fromtimestamp(entity.available_from, tz=UTC)
            if entity.available_from is not None
            else None
        )
        model.processing_status = entity.processing_status
        model.status = entity.status
        model.updated_by = entity.updated_by

    async def all_by_candidate(
        self,
        candidate_id: UUID,
        odata_options: ODataQueryOptions | None = None,  # noqa: ARG002
    ) -> list[Cv]:
        models = await CvModel.filter(candidate_id=candidate_id).all()
        return [m.to_entity() for m in models]
