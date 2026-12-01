from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from modules.cv.domain.entities.education import Education
from shared.presentation.datetime_fields import to_api_datetime
from shared.presentation.dtos import EntityResponseDTO


class EducationDTO(EntityResponseDTO):
    institution: str | None
    degree: str | None
    field_of_study: str | None
    start_date: datetime | None
    end_date: datetime | None
    gpa: Decimal | None
    description: str | None

    # ── cv_structured v2 ──────────────────────────────────────────────────────
    is_tech_major: bool = False
    gpa_scale: float | None = None

    @classmethod
    def from_entity(cls, e: Education) -> EducationDTO:
        return cls(
            id=str(e.id),
            institution=e.institution,
            degree=e.degree,
            field_of_study=e.field_of_study,
            start_date=to_api_datetime(e.start_date),
            end_date=to_api_datetime(e.end_date),
            gpa=e.gpa,
            description=e.description,
            is_tech_major=e.is_tech_major,
            gpa_scale=e.gpa_scale,
            created_at=to_api_datetime(e.created_at),
            updated_at=to_api_datetime(e.updated_at),
        )
