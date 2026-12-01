from __future__ import annotations

from datetime import datetime

from pydantic import ConfigDict, Field

from modules.cv.domain.entities.cv import Cv
from modules.cv.domain.enums import CvStatus
from shared.presentation.datetime_fields import to_api_datetime
from shared.presentation.dtos import RequestDTO, ResponseDTO


class UpdateCvStatusRequestDTO(RequestDTO):
    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    status: CvStatus = Field(
        ...,
        description=(
            'Trạng thái CV: draft, active, archived; '
            'cv_passed, cv_failed (vòng CV); '
            'interview_passed, interview_failed (vòng phỏng vấn).'
        ),
    )


class CvStatusDTO(ResponseDTO):
    id: str
    status: str
    updated_at: datetime

    @classmethod
    def from_entity(cls, entity: Cv) -> CvStatusDTO:
        return cls(
            id=str(entity.id),
            status=CvStatus(entity.status).value,
            updated_at=to_api_datetime(entity.updated_at) or datetime.now(),
        )