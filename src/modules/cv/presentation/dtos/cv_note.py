from __future__ import annotations

from datetime import datetime

from pydantic import ConfigDict, Field

from modules.cv.domain.entities.cv import Cv
from shared.presentation.datetime_fields import to_api_datetime
from shared.presentation.dtos import RequestDTO, ResponseDTO


class UpdateCvNoteRequestDTO(RequestDTO):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=False)

    note: str | None = Field(
        ...,
        max_length=200_000,
        description='Ghi chú nội bộ HR; gửi null để xóa.',
    )


class CvNoteDTO(ResponseDTO):
    id: str
    note: str | None
    updated_at: datetime

    @classmethod
    def from_entity(cls, entity: Cv) -> CvNoteDTO:
        return cls(
            id=str(entity.id),
            note=entity.note,
            updated_at=to_api_datetime(entity.updated_at) or datetime.now(),
        )
