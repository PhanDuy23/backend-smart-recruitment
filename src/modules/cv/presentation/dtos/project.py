from __future__ import annotations

from datetime import datetime

from modules.cv.domain.entities.project import Project
from shared.presentation.datetime_fields import to_api_datetime
from shared.presentation.dtos import EntityResponseDTO


class ProjectDTO(EntityResponseDTO):
    name: str | None
    description: str | None
    role: str | None
    start_date: datetime | None
    end_date: datetime | None
    team_size: int | None
    responsibilities: str | None
    achievements: str | None
    project_url: str | None
    github_url: str | None

    # ── cv_structured v2 ──────────────────────────────────────────────────────
    duration_months: int | None = None
    has_public_repo: bool = False
    skills_canonical: list[str] = []
    domains: list[str] = []
    technical_focus: list[str] = []
    depth_evaluation: dict | None = None

    @classmethod
    def from_entity(cls, e: Project) -> ProjectDTO:
        return cls(
            id=str(e.id),
            name=e.name,
            description=e.description,
            role=e.role,
            start_date=to_api_datetime(e.start_date),
            end_date=to_api_datetime(e.end_date),
            team_size=e.team_size,
            responsibilities=e.responsibilities,
            achievements=e.achievements,
            project_url=e.project_url,
            github_url=e.github_url,
            duration_months=e.duration_months,
            has_public_repo=e.has_public_repo,
            skills_canonical=e.skills_canonical,
            domains=e.domains,
            technical_focus=e.technical_focus,
            depth_evaluation=(
                e.depth_evaluation.__dict__
                if e.depth_evaluation and not isinstance(e.depth_evaluation, dict)
                else e.depth_evaluation
            ),
            created_at=to_api_datetime(e.created_at),
            updated_at=to_api_datetime(e.updated_at),
        )
