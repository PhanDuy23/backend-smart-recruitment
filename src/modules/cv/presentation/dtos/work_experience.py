from __future__ import annotations

from datetime import datetime

from modules.cv.domain.entities.work_experience import WorkExperience
from shared.presentation.datetime_fields import to_api_datetime
from shared.presentation.dtos import EntityResponseDTO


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
            created_at=to_api_datetime(e.created_at),
            updated_at=to_api_datetime(e.updated_at),
        )
