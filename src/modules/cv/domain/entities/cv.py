from decimal import Decimal
from typing import Self
from uuid import UUID

from pydantic import Field

from modules.cv.domain.enums import CvProcessingStatus, CvStatus
from shared.domain.bases.entity import Entity


class Cv(Entity):
    candidate_id: UUID
    recruitment_session_id: UUID
    cv_level_id: UUID | None = None
    level: str | None = None  # Extracted by LLM: Intern|Junior|Middle|Senior|Lead|Principal
    title: str = Field(min_length=1, max_length=255)
    summary: str | None = None
    note: str | None = None
    interview_schedule: str | None = None
    interview_mode: str | None = None
    interview_location: str | None = None

    total_months_of_experience: int | None = None

    processing_status: CvProcessingStatus = CvProcessingStatus.PENDING
    status: CvStatus = CvStatus.DRAFT
    error_reason: str | None = None

    cv_structured_json: dict | None = None  # Enriched cv_structured snapshot (JSONB)
    extraction_baseline_json: dict | None = None  # First-extract snapshot for accuracy eval

    # ── cv_structured v2 aggregates (Python-computed) ────────────────────────
    experience_stats: dict | None = None
    proven_skills: list = Field(default_factory=list)
    red_flags: dict | None = None

    final_score: Decimal | None = None
    score: dict | None = None

    created_by: UUID | None = None
    updated_by: UUID | None = None
    deleted_at: float | None = None  # Unix timestamp, None = not deleted

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    @property
    def is_processed(self) -> bool:
        return self.processing_status == CvProcessingStatus.COMPLETED

    class Builder(Entity.Builder):
        def __init__(self) -> None:
            super().__init__()

            self._candidate_id = None
            self._recruitment_session_id = None
            self._cv_level_id = None
            self._level = None
            self._title = None
            self._summary = None
            self._note = None
            self._interview_schedule = None
            self._interview_mode = None
            self._interview_location = None
            self._total_months_of_experience = None
            self._processing_status = CvProcessingStatus.PENDING
            self._status = CvStatus.DRAFT
            self._error_reason = None
            self._cv_structured_json = None
            self._extraction_baseline_json = None
            self._experience_stats = None
            self._proven_skills: list = []
            self._red_flags = None
            self._final_score = None
            self._score = None
            self._created_by = None
            self._updated_by = None
            self._deleted_at = None

        def with_candidate_id(self, candidate_id: UUID) -> Self:
            self._candidate_id = candidate_id
            return self

        def with_recruitment_session_id(self, recruitment_session_id: UUID) -> Self:
            self._recruitment_session_id = recruitment_session_id
            return self

        def with_cv_level_id(self, cv_level_id: UUID | None) -> Self:
            self._cv_level_id = cv_level_id
            return self

        def with_level(self, level: str | None) -> Self:
            self._level = level
            return self

        def with_title(self, title: str) -> Self:
            self._title = title
            return self

        def with_summary(self, summary: str | None) -> Self:
            self._summary = summary
            return self

        def with_note(self, note: str | None) -> Self:
            self._note = note
            return self

        def with_interview_schedule(self, interview_schedule: str | None) -> Self:
            self._interview_schedule = interview_schedule
            return self

        def with_interview_mode(self, interview_mode: str | None) -> Self:
            self._interview_mode = interview_mode
            return self

        def with_interview_location(self, interview_location: str | None) -> Self:
            self._interview_location = interview_location
            return self

        def with_total_months_of_experience(
            self, total_months_of_experience: int | None
        ) -> Self:
            self._total_months_of_experience = total_months_of_experience
            return self

        def with_expected_salary(self, expected_salary: object) -> Self:  # noqa: ARG002 — kept for call-site compatibility during migration
            return self

        def with_currency(self, currency: object) -> Self:  # noqa: ARG002
            return self

        def with_available_from(self, available_from: object) -> Self:  # noqa: ARG002
            return self

        def with_processing_status(
            self, processing_status: CvProcessingStatus | str
        ) -> Self:
            self._processing_status = processing_status
            return self

        def with_status(self, status: CvStatus | str) -> Self:
            self._status = status
            return self

        def with_error_reason(self, error_reason: str | None) -> Self:
            self._error_reason = error_reason
            return self

        def with_cv_structured_json(self, cv_structured_json: dict | None) -> Self:
            self._cv_structured_json = cv_structured_json
            return self

        def with_extraction_baseline_json(
            self, extraction_baseline_json: dict | None
        ) -> Self:
            self._extraction_baseline_json = extraction_baseline_json
            return self

        def with_experience_stats(self, experience_stats: dict | None) -> Self:
            self._experience_stats = experience_stats
            return self

        def with_proven_skills(self, proven_skills: list) -> Self:
            self._proven_skills = proven_skills
            return self

        def with_red_flags(self, red_flags: dict | None) -> Self:
            self._red_flags = red_flags
            return self

        def with_final_score(self, final_score: Decimal | None) -> Self:
            self._final_score = final_score
            return self

        def with_score(self, score: dict | None) -> Self:
            self._score = score
            return self

        def with_created_by(self, created_by: UUID | None) -> Self:
            self._created_by = created_by
            return self

        def with_updated_by(self, updated_by: UUID | None) -> Self:
            self._updated_by = updated_by
            return self

        def with_deleted_at(self, deleted_at: float | None) -> Self:
            self._deleted_at = deleted_at
            return self

        def build(self) -> 'Cv':
            return Cv.model_validate(
                {
                    'id': self._id,
                    'candidate_id': self._candidate_id,
                    'recruitment_session_id': self._recruitment_session_id,
                    'cv_level_id': self._cv_level_id,
                    'level': self._level,
                    'title': self._title,
                    'summary': self._summary,
                    'note': self._note,
                    'interview_schedule': self._interview_schedule,
                    'interview_mode': self._interview_mode,
                    'interview_location': self._interview_location,
                    'total_months_of_experience': self._total_months_of_experience,
                    'processing_status': self._processing_status,
                    'status': self._status,
                    'error_reason': self._error_reason,
                    'cv_structured_json': self._cv_structured_json,
                    'extraction_baseline_json': self._extraction_baseline_json,
                    'experience_stats': self._experience_stats,
                    'proven_skills': self._proven_skills,
                    'red_flags': self._red_flags,
                    'final_score': self._final_score,
                    'score': self._score,
                    'created_by': self._created_by,
                    'updated_by': self._updated_by,
                    'deleted_at': self._deleted_at,
                }
            )
