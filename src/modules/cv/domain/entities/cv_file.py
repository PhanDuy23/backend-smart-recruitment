from typing import Self
from uuid import UUID

from pydantic import Field

from modules.cv.domain.enums import CvFileType, CvProcessingStatus
from shared.domain.bases.entity import Entity


class CvFile(Entity):
    """Represents a single uploaded file attached to a CV.

    A CV can have multiple files (e.g. main resume PDF + portfolio PDF).
    The extracted_text field holds the raw text parsed from the file for AI processing.
    """

    cv_id: UUID
    tenant_id: UUID

    file_name: str = Field(min_length=1, max_length=500)
    file_path: str = Field(min_length=1, max_length=1000)
    file_type: CvFileType
    file_size: int  # bytes

    extracted_text: str | None = None
    processing_status: CvProcessingStatus = CvProcessingStatus.PENDING

    is_primary: bool = False  # marks the main/canonical file of the CV

    created_by: UUID | None = None

    class Builder(Entity.Builder):
        def __init__(self) -> None:
            super().__init__()
            self._cv_id = None
            self._tenant_id = None
            self._file_name = None
            self._file_path = None
            self._file_type = None
            self._file_size = None
            self._extracted_text = None
            self._processing_status = CvProcessingStatus.PENDING
            self._is_primary = False
            self._created_by = None

        def with_cv_id(self, cv_id: UUID) -> Self:
            self._cv_id = cv_id
            return self

        def with_tenant_id(self, tenant_id: UUID) -> Self:
            self._tenant_id = tenant_id
            return self

        def with_file_name(self, file_name: str) -> Self:
            self._file_name = file_name
            return self

        def with_file_path(self, file_path: str) -> Self:
            self._file_path = file_path
            return self

        def with_file_type(self, file_type: CvFileType | str) -> Self:
            self._file_type = file_type
            return self

        def with_file_size(self, file_size: int) -> Self:
            self._file_size = file_size
            return self

        def with_extracted_text(self, extracted_text: str | None) -> Self:
            self._extracted_text = extracted_text
            return self

        def with_processing_status(
            self, processing_status: CvProcessingStatus | str
        ) -> Self:
            self._processing_status = processing_status
            return self

        def with_is_primary(self, is_primary: bool) -> Self:
            self._is_primary = is_primary
            return self

        def with_created_by(self, created_by: UUID | None) -> Self:
            self._created_by = created_by
            return self

        def build(self) -> 'CvFile':
            return CvFile.model_validate(
                {
                    'id': self._id,
                    'cv_id': self._cv_id,
                    'tenant_id': self._tenant_id,
                    'file_name': self._file_name,
                    'file_path': self._file_path,
                    'file_type': self._file_type,
                    'file_size': self._file_size,
                    'extracted_text': self._extracted_text,
                    'processing_status': self._processing_status,
                    'is_primary': self._is_primary,
                    'created_by': self._created_by,
                }
            )
