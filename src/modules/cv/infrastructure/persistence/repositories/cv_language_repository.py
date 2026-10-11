from uuid import UUID

from modules.cv.domain.entities.cv_language import CvLanguage
from modules.cv.domain.interfaces.cv_language_repository import CvLanguageRepositoryABC
from modules.cv.infrastructure.persistence.models.tables.language import CvLanguageModel
from shared.infrastructure.persistence.repositories.sqlactive import SQLActiveRepository


class SQLCvLanguageRepository(
    SQLActiveRepository[CvLanguage, CvLanguageModel], CvLanguageRepositoryABC
):
    @property
    def model_class(self) -> type[CvLanguageModel]:
        return CvLanguageModel

    def _apply_update(self, model: CvLanguageModel, entity: CvLanguage) -> None:  # type: ignore[override]
        model.proficiency = entity.proficiency
        model.certificate = entity.certificate
        model.updated_by = entity.updated_by

    async def all_by_cv(self, cv_id: UUID) -> list[CvLanguage]:
        models = await CvLanguageModel.filter(cv_id=cv_id).all()
        return [m.to_entity() for m in models]

    async def delete_by_cv(self, cv_id: UUID) -> None:
        models = await CvLanguageModel.filter(cv_id=cv_id).all()
        for m in models:
            await m.delete()
