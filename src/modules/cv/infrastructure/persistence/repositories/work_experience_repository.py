from datetime import UTC, datetime
from uuid import UUID

from modules.cv.domain.entities.work_experience import WorkExperience
from modules.cv.domain.interfaces.work_experience_repository import (
    WorkExperienceRepositoryABC,
)
from modules.cv.infrastructure.persistence.models.tables.work_experience import (
    WorkExperienceModel,
)
from shared.infrastructure.persistence.repositories.sqlactive import SQLActiveRepository


class SQLWorkExperienceRepository(
    SQLActiveRepository[WorkExperience, WorkExperienceModel],
    WorkExperienceRepositoryABC,
):
    @property
    def model_class(self) -> type[WorkExperienceModel]:
        return WorkExperienceModel

    def _apply_update(  # type: ignore[override]
        self, model: WorkExperienceModel, entity: WorkExperience
    ) -> None:
        model.company_name = entity.company_name
        model.position = entity.position
        model.employment_type = entity.employment_type
        model.location = entity.location
        model.start_date = (
            datetime.fromtimestamp(entity.start_date, tz=UTC)
            if entity.start_date
            else None
        )
        model.end_date = (
            datetime.fromtimestamp(entity.end_date, tz=UTC)
            if entity.end_date
            else None
        )
        model.is_current = entity.is_current
        model.description = entity.description
        model.responsibilities = entity.responsibilities
        model.achievements = entity.achievements
        model.updated_by = entity.updated_by

    async def all_by_cv(self, cv_id: UUID) -> list[WorkExperience]:
        models = await WorkExperienceModel.filter(cv_id=cv_id).all()
        return [m.to_entity() for m in models]

    async def delete_by_cv(self, cv_id: UUID) -> None:
        models = await WorkExperienceModel.filter(cv_id=cv_id).all()
        for m in models:
            await m.delete()
