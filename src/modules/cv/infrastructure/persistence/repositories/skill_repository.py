from modules.cv.domain.entities.skill import Skill
from modules.cv.domain.enums import SkillType
from modules.cv.domain.interfaces.skill_repository import SkillRepositoryABC
from modules.cv.infrastructure.persistence.models.tables.skill import SkillModel
from shared.infrastructure.persistence.repositories.sqlactive import SQLActiveRepository


class SQLSkillRepository(SQLActiveRepository[Skill, SkillModel], SkillRepositoryABC):
    @property
    def model_class(self) -> type[SkillModel]:
        return SkillModel

    def _apply_update(self, model: SkillModel, entity: Skill) -> None:  # type: ignore[override]
        model.skill_type = entity.skill_type
        model.name = entity.name
        model.description = entity.description
        model.canonical = entity.canonical

    async def get_or_create(
        self,
        name: str,
        skill_type: int,
        canonical: str | None = None,
    ) -> Skill:
        existing = await SkillModel.filter(name=name).all()
        if existing:
            model = existing[0]
            if canonical and not model.canonical:
                model.canonical = canonical
                await model.save()
            return model.to_entity()

        skill = (
            Skill.Builder()
            .with_name(name)
            .with_skill_type(SkillType(skill_type))
            .with_canonical(canonical)
            .build()
        )
        return await self.create(skill)
