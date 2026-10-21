"""Mock in-memory repository cho WorkExperience — dùng trong test."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel

from modules.cv.domain.entities.work_experience import WorkExperience
from modules.cv.domain.interfaces.work_experience_repository import (
    WorkExperienceRepositoryABC,
)
from shared.infrastructure.persistence.repositories.mock import MockRepository


class _MockWorkExperienceModel(BaseModel):
    id: UUID
    cv_id: UUID
    company_name: str | None
    position: str | None
    employment_type: str | None = None
    location: str | None = None
    start_date: float | None = None
    end_date: float | None = None
    is_current: bool = False
    description: str | None = None
    responsibilities: str | None = None
    achievements: str | None = None
    created_by: UUID | None = None
    updated_by: UUID | None = None
    created_at: float = 0.0
    updated_at: float = 0.0

    def to_entity(self) -> WorkExperience:
        return WorkExperience(
            id=self.id,
            cv_id=self.cv_id,
            company_name=self.company_name,
            position=self.position,
            employment_type=self.employment_type,  # type: ignore[arg-type]
            location=self.location,
            start_date=self.start_date,
            end_date=self.end_date,
            is_current=self.is_current,
            description=self.description,
            responsibilities=self.responsibilities,
            achievements=self.achievements,
            created_by=self.created_by,
            updated_by=self.updated_by,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, e: WorkExperience) -> '_MockWorkExperienceModel':
        return cls(
            id=e.id,
            cv_id=e.cv_id,
            company_name=e.company_name,
            position=e.position,
            employment_type=e.employment_type.value if e.employment_type else None,
            location=e.location,
            start_date=e.start_date,
            end_date=e.end_date,
            is_current=e.is_current,
            description=e.description,
            responsibilities=e.responsibilities,
            achievements=e.achievements,
            created_by=e.created_by,
            updated_by=e.updated_by,
            created_at=e.created_at,
            updated_at=e.updated_at,
        )


class MockWorkExperienceRepository(
    MockRepository[WorkExperience, _MockWorkExperienceModel],
    WorkExperienceRepositoryABC,
):
    def _to_mock_model(
        self, entity: WorkExperience, **_kwargs: Any
    ) -> _MockWorkExperienceModel:
        return _MockWorkExperienceModel.from_entity(entity)

    async def all_by_cv(self, cv_id: UUID) -> list[WorkExperience]:
        return [m.to_entity() for m in self._storage.values() if m.cv_id == cv_id]

    async def delete_by_cv(self, cv_id: UUID) -> None:
        ids = [k for k, m in self._storage.items() if m.cv_id == cv_id]
        for id_ in ids:
            self._storage.pop(id_)
