from __future__ import annotations

from modules.cv.domain.entities.project import Project
from shared.presentation.dtos import EntityResponseDTO


class ProjectDTO(EntityResponseDTO):
    name: str | None
    description: str | None
    role: str | None
    start_date: float | None
    end_date: float | None
    team_size: int | None
    responsibilities: str | None
    achievements: str | None
    project_url: str | None
    github_url: str | None

    @classmethod
    def from_entity(cls, e: Project) -> ProjectDTO:
        return cls(
            id=str(e.id),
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
            created_at=e.created_at,
            updated_at=e.updated_at,
        )
