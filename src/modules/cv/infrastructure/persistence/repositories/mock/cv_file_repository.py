"""Mock in-memory repository cho CvFile — dùng trong test."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel

from modules.cv.domain.entities.cv_file import CvFile
from modules.cv.domain.enums import CvFileType, CvProcessingStatus
from modules.cv.domain.interfaces.cv_file_repository import CvFileRepositoryABC
from shared.infrastructure.persistence.repositories.mock import MockRepository


class _MockCvFileModel(BaseModel):
    id: UUID
    cv_id: UUID
    file_name: str
    file_path: str
    file_type: str
    file_size: int
    extracted_text: str | None = None
    extraction_report: dict | None = None
    processing_status: str = CvProcessingStatus.PENDING
    is_primary: bool = False
    created_by: UUID | None = None
    created_at: float = 0.0
    updated_at: float = 0.0

    def to_entity(self) -> CvFile:
        return CvFile(
            id=self.id,
            cv_id=self.cv_id,
            file_name=self.file_name,
            file_path=self.file_path,
            file_type=CvFileType(self.file_type),
            file_size=self.file_size,
            extracted_text=self.extracted_text,
            extraction_report=self.extraction_report,
            processing_status=CvProcessingStatus(self.processing_status),
            is_primary=self.is_primary,
            created_by=self.created_by,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, entity: CvFile) -> '_MockCvFileModel':
        return cls(
            id=entity.id,
            cv_id=entity.cv_id,
            file_name=entity.file_name,
            file_path=entity.file_path,
            file_type=entity.file_type.value,
            file_size=entity.file_size,
            extracted_text=entity.extracted_text,
            extraction_report=entity.extraction_report,
            processing_status=entity.processing_status.value,
            is_primary=entity.is_primary,
            created_by=entity.created_by,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


class MockCvFileRepository(
    MockRepository[CvFile, _MockCvFileModel], CvFileRepositoryABC
):
    def _to_mock_model(self, entity: CvFile, **_kwargs: Any) -> _MockCvFileModel:
        return _MockCvFileModel.from_entity(entity)

    async def all_by_cv(self, cv_id: UUID) -> list[CvFile]:
        return [m.to_entity() for m in self._storage.values() if m.cv_id == cv_id]
