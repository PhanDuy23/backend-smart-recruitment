from uuid import UUID

from modules.cv.domain.entities.skill import Skill
from modules.cv.domain.enums import SkillType
from modules.cv.domain.interfaces.skill_repository import SkillRepositoryABC
from modules.cv.infrastructure.persistence.models.tables.skill import SkillModel
from shared.infrastructure.persistence.repositories.sqlactive import SQLActiveRepository


class SQLSkillRepository(
    SQLActiveRepository[Skill, SkillModel], SkillRepositoryABC
):
    @property
    def model_class(self) -> type[SkillModel]:
        return SkillModel

    def _apply_update(self, model: SkillModel, entity: Skill) -> None:  # type: ignore[override]
        model.skill_type = entity.skill_type
        model.name = entity.name
        model.description = entity.description

    async def get_or_create(
        self, tenant_id: UUID, name: str, skill_type: int
    ) -> Skill:
        existing = await SkillModel.filter(tenant_id=tenant_id, name=name).all()
        if existing:
            return existing[0].to_entity()

        skill = (
            Skill.Builder()
            .with_tenant_id(tenant_id)
            .with_name(name)
            .with_skill_type(SkillType(skill_type))
            .build()
        )
        return await self.create(skill)
