from datetime import UTC, datetime
from uuid import UUID

from odata_v4_query import ODataQueryOptions

from modules.cv.domain.entities.cv import Cv
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from shared.infrastructure.persistence.repositories.sqlactive import (
    SQLActiveRepository,
)


class SQLCvRepository(
    SQLActiveRepository[Cv, CvModel], CvRepositoryABC
):
    @property
    def model_class(self) -> type[CvModel]:
        return CvModel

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
            if entity.available_from is not None else None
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
