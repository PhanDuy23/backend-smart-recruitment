from __future__ import annotations

from modules.cv.domain.entities.cv_level import CvLevel
from shared.presentation.datetime_fields import to_api_datetime
from shared.presentation.dtos import EntityResponseDTO


class CvLevelDTO(EntityResponseDTO):
    name: str
    description: str | None
    order: int

    @classmethod
    def from_entity(cls, e: CvLevel) -> CvLevelDTO:
        return cls(
            id=str(e.id),
            name=e.name,
            description=e.description,
            order=e.order,
            created_at=to_api_datetime(e.created_at),
            updated_at=to_api_datetime(e.updated_at),
        )
