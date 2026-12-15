"""Mock in-memory repository cho Cv — dùng trong test."""

from decimal import Decimal
from typing import Any
from uuid import UUID

from odata_v4_query import ODataQueryOptions
from pydantic import BaseModel

from modules.cv.domain.entities.cv import Cv
from modules.cv.domain.enums import CvProcessingStatus, CvStatus
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from shared.infrastructure.persistence.repositories.mock import MockRepository


class _MockCvModel(BaseModel):
    id: UUID
    candidate_id: UUID
    recruitment_session_id: UUID
    cv_level_id: UUID | None = None
    title: str
    summary: str | None = None
    note: str | None = None
    interview_schedule: str | None = None
    interview_mode: str | None = None
    interview_location: str | None = None
    total_months_of_experience: int | None = None
    processing_status: str = CvProcessingStatus.PENDING
    status: str = CvStatus.DRAFT
    created_by: UUID | None = None
    updated_by: UUID | None = None
    deleted_at: float | None = None
    created_at: float = 0.0
    updated_at: float = 0.0
    final_score: Decimal | None = None
    score: dict | None = None

    def to_entity(self) -> Cv:
        return Cv(
            id=self.id,
            candidate_id=self.candidate_id,
            recruitment_session_id=self.recruitment_session_id,
            cv_level_id=self.cv_level_id,
            title=self.title,
            summary=self.summary,
            note=self.note,
            interview_schedule=self.interview_schedule,
            interview_mode=self.interview_mode,
            interview_location=self.interview_location,
            total_months_of_experience=self.total_months_of_experience,
            processing_status=self.processing_status,  # type: ignore[arg-type]
            status=self.status,  # type: ignore[arg-type]
            created_by=self.created_by,
            updated_by=self.updated_by,
            deleted_at=self.deleted_at,
            created_at=self.created_at,
            updated_at=self.updated_at,
            final_score=self.final_score,
            score=self.score,
        )

    @classmethod
    def from_entity(cls, entity: Cv) -> '_MockCvModel':
        return cls(
            id=entity.id,
            candidate_id=entity.candidate_id,
            recruitment_session_id=entity.recruitment_session_id,
            cv_level_id=entity.cv_level_id,
            title=entity.title,
            summary=entity.summary,
            note=entity.note,
            interview_schedule=entity.interview_schedule,
            interview_mode=entity.interview_mode,
            interview_location=entity.interview_location,
            total_months_of_experience=entity.total_months_of_experience,
            processing_status=entity.processing_status.value,
            status=entity.status.value,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
            deleted_at=entity.deleted_at,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            final_score=entity.final_score,
            score=entity.score,
        )


class MockCvRepository(MockRepository[Cv, _MockCvModel], CvRepositoryABC):
    def _to_mock_model(self, entity: Cv, **_kwargs: Any) -> _MockCvModel:
        return _MockCvModel.from_entity(entity)

    async def all_by_candidate(
        self,
        candidate_id: UUID,
        odata_options: ODataQueryOptions | None = None,  # noqa: ARG002
    ) -> list[Cv]:
        return [
            m.to_entity()
            for m in self._storage.values()
            if m.candidate_id == candidate_id
        ]
