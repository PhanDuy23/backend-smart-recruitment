"""Mock in-memory repositories cho Skill và CvSkill — dùng trong test."""

from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from modules.cv.domain.entities.cv_skill import CvSkill
from modules.cv.domain.entities.skill import Skill
from modules.cv.domain.enums import SkillType
from modules.cv.domain.interfaces.cv_skill_repository import CvSkillRepositoryABC
from modules.cv.domain.interfaces.skill_repository import SkillRepositoryABC
from shared.infrastructure.persistence.repositories.mock import MockRepository

# ── Skill ──────────────────────────────────────────────────────────────────────

class _MockSkillModel(BaseModel):
    id: UUID
    tenant_id: UUID
    skill_type: int
    name: str
    description: str | None = None
    created_at: float = 0.0
    updated_at: float = 0.0

    def to_entity(self) -> Skill:
        return Skill(
            id=self.id, tenant_id=self.tenant_id,
            skill_type=SkillType(self.skill_type),
            name=self.name, description=self.description,
            created_at=self.created_at, updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, e: Skill) -> '_MockSkillModel':
        return cls(
            id=e.id, tenant_id=e.tenant_id, skill_type=int(e.skill_type),
            name=e.name, description=e.description,
            created_at=e.created_at, updated_at=e.updated_at,
        )


class MockSkillRepository(
    MockRepository[Skill, _MockSkillModel], SkillRepositoryABC
):
    def _to_mock_model(self, entity: Skill, **_kwargs: Any) -> _MockSkillModel:
        return _MockSkillModel.from_entity(entity)

    async def get_or_create(
        self, tenant_id: UUID, name: str, skill_type: int
    ) -> Skill:
        for m in self._storage.values():
            if m.tenant_id == tenant_id and m.name == name:
                return m.to_entity()
        skill = (
            Skill.Builder()
            .with_tenant_id(tenant_id)
            .with_skill_type(SkillType(skill_type))
            .with_name(name)
            .build()
        )
        return await self.create(skill)


# ── CvSkill ────────────────────────────────────────────────────────────────────

class _MockCvSkillModel(BaseModel):
    id: UUID
    tenant_id: UUID
    cv_id: UUID
    skill_id: UUID
    years_of_experience: Decimal | None = None
    created_by: UUID | None = None
    updated_by: UUID | None = None
    created_at: float = 0.0
    updated_at: float = 0.0

    def to_entity(self) -> CvSkill:
        return CvSkill(
            id=self.id, tenant_id=self.tenant_id, cv_id=self.cv_id,
            skill_id=self.skill_id, years_of_experience=self.years_of_experience,
            created_by=self.created_by, updated_by=self.updated_by,
            created_at=self.created_at, updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, e: CvSkill) -> '_MockCvSkillModel':
        return cls(
            id=e.id, tenant_id=e.tenant_id, cv_id=e.cv_id,
            skill_id=e.skill_id, years_of_experience=e.years_of_experience,
            created_by=e.created_by, updated_by=e.updated_by,
            created_at=e.created_at, updated_at=e.updated_at,
        )


class MockCvSkillRepository(
    MockRepository[CvSkill, _MockCvSkillModel], CvSkillRepositoryABC
):
    def _to_mock_model(self, entity: CvSkill, **_kwargs: Any) -> _MockCvSkillModel:
        return _MockCvSkillModel.from_entity(entity)

    async def all_by_cv(self, cv_id: UUID) -> list[CvSkill]:
        return [m.to_entity() for m in self._storage.values() if m.cv_id == cv_id]

    async def delete_by_cv(self, cv_id: UUID) -> None:
        ids = [k for k, m in self._storage.items() if m.cv_id == cv_id]
        for id_ in ids:
            self._storage.pop(id_)
