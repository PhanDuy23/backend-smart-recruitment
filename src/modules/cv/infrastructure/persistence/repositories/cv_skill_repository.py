from uuid import UUID

from modules.cv.domain.entities.cv_skill import CvSkill
from modules.cv.domain.interfaces.cv_skill_repository import CvSkillRepositoryABC
from modules.cv.infrastructure.persistence.models.tables.skill import CvSkillModel
from shared.infrastructure.persistence.repositories.sqlactive import SQLActiveRepository


class SQLCvSkillRepository(
    SQLActiveRepository[CvSkill, CvSkillModel], CvSkillRepositoryABC
):
    @property
    def model_class(self) -> type[CvSkillModel]:
        return CvSkillModel

    def _apply_update(self, model: CvSkillModel, entity: CvSkill) -> None:  # type: ignore[override]
        model.months_of_experience = entity.months_of_experience
        model.updated_by = entity.updated_by

    async def all_by_cv(self, cv_id: UUID) -> list[CvSkill]:
        models = await CvSkillModel.filter(cv_id=cv_id).all()
        return [m.to_entity() for m in models]

    async def delete_by_cv(self, cv_id: UUID) -> None:
        models = await CvSkillModel.filter(cv_id=cv_id).all()
        for m in models:
            await m.delete()
