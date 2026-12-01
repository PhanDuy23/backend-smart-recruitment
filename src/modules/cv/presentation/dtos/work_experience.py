
from __future__ import annotations

from datetime import datetime

from modules.cv.domain.entities.work_experience import WorkExperience
from shared.presentation.dtos import EntityResponseDTO
from shared.presentation.datetime_fields import to_api_datetime


class DepthEvaluationDTO(EntityResponseDTO):
    technical_complexity_score: int
    impact_score: int
    ownership_level: str
    evidence_quote: str


class WorkExperienceDTO(EntityResponseDTO):
    company_name: str | None
    position: str | None
    employment_type: str | None
    location: str | None
    start_date: datetime | None
    end_date: datetime | None
    is_current: bool
    description: str | None
    responsibilities: str | None
    achievements: str | None

    # ── cv_structured v2 ──────────────────────────────────────────────────────
    duration_months: int | None = None
    skills_canonical: list[str] = []
    domains: list[str] = []
    technical_focus: list[str] = []
    depth_evaluation: dict | None = None

    @classmethod
    def from_entity(cls, e: WorkExperience) -> WorkExperienceDTO:
        return cls(
            id=str(e.id),
            company_name=e.company_name,
            position=e.position,
            employment_type=e.employment_type.value if e.employment_type else None,
            location=e.location,
            start_date=to_api_datetime(e.start_date),
            end_date=to_api_datetime(e.end_date),
            is_current=e.is_current,
            description=e.description,
            responsibilities=e.responsibilities,
            achievements=e.achievements,
            duration_months=e.duration_months,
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
