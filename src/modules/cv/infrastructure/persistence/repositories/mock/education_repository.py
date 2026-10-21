"""Mock in-memory repository cho Education — dùng trong test."""

from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from modules.cv.domain.entities.education import Education
from modules.cv.domain.interfaces.education_repository import EducationRepositoryABC
from shared.infrastructure.persistence.repositories.mock import MockRepository


class _MockEducationModel(BaseModel):
    id: UUID
    cv_id: UUID
    institution: str | None
    degree: str | None = None
    field_of_study: str | None = None
    start_date: float | None = None
    end_date: float | None = None
    gpa: Decimal | None = None
    description: str | None = None
    created_by: UUID | None = None
    updated_by: UUID | None = None
    created_at: float = 0.0
    updated_at: float = 0.0

    def to_entity(self) -> Education:
        return Education(
            id=self.id,
            cv_id=self.cv_id,
            institution=self.institution,
            degree=self.degree,
            field_of_study=self.field_of_study,
            start_date=self.start_date,
            end_date=self.end_date,
            gpa=self.gpa,
            description=self.description,
            created_by=self.created_by,
            updated_by=self.updated_by,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, e: Education) -> '_MockEducationModel':
        return cls(
            id=e.id,
            cv_id=e.cv_id,
            institution=e.institution,
            degree=e.degree,
            field_of_study=e.field_of_study,
            start_date=e.start_date,
            end_date=e.end_date,
            gpa=e.gpa,
            description=e.description,
            created_by=e.created_by,
            updated_by=e.updated_by,
            created_at=e.created_at,
            updated_at=e.updated_at,
        )


class MockEducationRepository(
    MockRepository[Education, _MockEducationModel], EducationRepositoryABC
):
    def _to_mock_model(self, entity: Education, **_kwargs: Any) -> _MockEducationModel:
        return _MockEducationModel.from_entity(entity)

    async def all_by_cv(self, cv_id: UUID) -> list[Education]:
        return [m.to_entity() for m in self._storage.values() if m.cv_id == cv_id]

    async def delete_by_cv(self, cv_id: UUID) -> None:
        ids = [k for k, m in self._storage.items() if m.cv_id == cv_id]
        for id_ in ids:
            self._storage.pop(id_)
