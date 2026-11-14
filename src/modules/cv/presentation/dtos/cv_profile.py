"""Flat CV profile DTO returned after PATCH /cvs/{id}."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from modules.cv.domain.entities.cv import Cv
from modules.cv.domain.enums import CvProcessingStatus, CvStatus
from shared.presentation.datetime_fields import to_api_datetime
from shared.presentation.dtos import EntityResponseDTO


class CvProfileDTO(EntityResponseDTO):
    candidate_id: UUID
    recruitment_session_id: UUID
    cv_level_id: UUID | None
    title: str
    summary: str | None
    note: str | None
    interview_schedule: str | None = None
    total_months_of_experience: int | None
    expected_salary: Decimal | None
    currency: str | None
    available_from: datetime | None
    processing_status: str
    status: str

    @classmethod
    def from_entity(cls, entity: Cv) -> CvProfileDTO:
        return cls(
            id=str(entity.id),
            candidate_id=entity.candidate_id,
            recruitment_session_id=entity.recruitment_session_id,
            cv_level_id=entity.cv_level_id,
            title=entity.title,
            summary=entity.summary,
            note=entity.note,
            interview_schedule=entity.interview_schedule,
            total_months_of_experience=entity.total_months_of_experience,
            expected_salary=entity.expected_salary,
            currency=entity.currency,
            available_from=to_api_datetime(entity.available_from),
            processing_status=CvProcessingStatus(entity.processing_status).value,
            status=CvStatus(entity.status).value,
            created_at=to_api_datetime(entity.created_at),
            updated_at=to_api_datetime(entity.updated_at),
        )
