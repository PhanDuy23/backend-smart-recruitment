from __future__ import annotations

from decimal import Decimal

from modules.cv.domain.entities.education import Education
from shared.presentation.dtos import EntityResponseDTO


class EducationDTO(EntityResponseDTO):
    institution: str | None
    degree: str | None
    field_of_study: str | None
    start_date: float | None
    end_date: float | None
    gpa: Decimal | None
    description: str | None

    @classmethod
    def from_entity(cls, e: Education) -> EducationDTO:
        return cls(
            id=str(e.id),
            institution=e.institution,
            degree=e.degree,
            field_of_study=e.field_of_study,
            start_date=e.start_date,
            end_date=e.end_date,
            gpa=e.gpa,
            description=e.description,
            created_at=e.created_at,
            updated_at=e.updated_at,
        )
