from __future__ import annotations

from datetime import datetime

from pydantic import ConfigDict, Field

from modules.cv.domain.entities.cv import Cv
from shared.presentation.datetime_fields import to_api_datetime
from shared.presentation.dtos import RequestDTO, ResponseDTO


class UpdateCvInterviewScheduleRequestDTO(RequestDTO):
    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    interview_schedule: str | None = Field(
        ...,
        max_length=2000,
        description='Lịch phỏng vấn (text tự do); gửi null để xóa.',
    )
    interview_mode: str | None = Field(
        default=None,
        max_length=50,
        description='Hình thức phỏng vấn: ONLINE hoặc OFFLINE.',
    )
    interview_location: str | None = Field(
        default=None,
        max_length=500,
        description='Link họp trực tuyến hoặc địa điểm phỏng vấn trực tiếp.',
    )


class CvInterviewScheduleDTO(ResponseDTO):
    id: str
    interview_schedule: str | None
    interview_mode: str | None = None
    interview_location: str | None = None
    updated_at: datetime

    @classmethod
    def from_entity(cls, entity: Cv) -> CvInterviewScheduleDTO:
        return cls(
            id=str(entity.id),
            interview_schedule=entity.interview_schedule,
            interview_mode=entity.interview_mode,
            interview_location=entity.interview_location,
            updated_at=to_api_datetime(entity.updated_at) or datetime.now(),
        )