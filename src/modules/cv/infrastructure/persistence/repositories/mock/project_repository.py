"""Mock in-memory repository cho Project — dùng trong test."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel

from modules.cv.domain.entities.project import Project
from modules.cv.domain.interfaces.project_repository import ProjectRepositoryABC
from shared.infrastructure.persistence.repositories.mock import MockRepository


class _MockProjectModel(BaseModel):
    id: UUID
    cv_id: UUID
    name: str | None
    description: str | None = None
    role: str | None = None
    start_date: float | None = None
    end_date: float | None = None
    team_size: int | None = None
    responsibilities: str | None = None
    achievements: str | None = None
    project_url: str | None = None
    github_url: str | None = None
    created_by: UUID | None = None
    updated_by: UUID | None = None
    created_at: float = 0.0
    updated_at: float = 0.0

    def to_entity(self) -> Project:
        return Project(
            id=self.id,
            cv_id=self.cv_id,
            name=self.name,
            description=self.description,
            role=self.role,
            start_date=self.start_date,
            end_date=self.end_date,
            team_size=self.team_size,
            responsibilities=self.responsibilities,
            achievements=self.achievements,
            project_url=self.project_url,
            github_url=self.github_url,
            created_by=self.created_by,
            updated_by=self.updated_by,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, e: Project) -> '_MockProjectModel':
        return cls(
            id=e.id,
            cv_id=e.cv_id,
            name=e.name,
            description=e.description,
            role=e.role,
            start_date=e.start_date,
            end_date=e.end_date,
            team_size=e.team_size,
            responsibilities=e.responsibilities,
            achievements=e.achievements,
            project_url=e.project_url,
            github_url=e.github_url,
            created_by=e.created_by,
            updated_by=e.updated_by,
            created_at=e.created_at,
            updated_at=e.updated_at,
        )


class MockProjectRepository(
    MockRepository[Project, _MockProjectModel], ProjectRepositoryABC
):
    def _to_mock_model(self, entity: Project, **_kwargs: Any) -> _MockProjectModel:
        return _MockProjectModel.from_entity(entity)

    async def all_by_cv(self, cv_id: UUID) -> list[Project]:
        return [m.to_entity() for m in self._storage.values() if m.cv_id == cv_id]

    async def delete_by_cv(self, cv_id: UUID) -> None:
        ids = [k for k, m in self._storage.items() if m.cv_id == cv_id]
        for id_ in ids:
            self._storage.pop(id_)
