from uuid import UUID

from modules.cv.domain.entities.education import Education
from modules.cv.domain.interfaces.education_repository import EducationRepositoryABC
from modules.cv.infrastructure.persistence.models.tables.education import EducationModel
from shared.infrastructure.persistence.repositories.sqlactive import SQLActiveRepository


class SQLEducationRepository(
    SQLActiveRepository[Education, EducationModel], EducationRepositoryABC
):
    @property
    def model_class(self) -> type[EducationModel]:
        return EducationModel

    def _apply_update(self, model: EducationModel, entity: Education) -> None:  # type: ignore[override]
        model.institution = entity.institution
        model.degree = entity.degree
        model.field_of_study = entity.field_of_study
        model.start_date = entity.start_date
        model.end_date = entity.end_date
        model.gpa = entity.gpa
        model.description = entity.description
        model.updated_by = entity.updated_by

    async def all_by_cv(self, cv_id: UUID) -> list[Education]:
        models = await EducationModel.filter(cv_id=cv_id).all()
        return [m.to_entity() for m in models]

    async def delete_by_cv(self, cv_id: UUID) -> None:
        models = await EducationModel.filter(cv_id=cv_id).all()
        for m in models:
            await m.delete()
