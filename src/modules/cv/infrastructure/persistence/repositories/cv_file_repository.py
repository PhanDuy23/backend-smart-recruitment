from uuid import UUID

from modules.cv.domain.entities.cv_file import CvFile
from modules.cv.domain.interfaces.cv_file_repository import CvFileRepositoryABC
from modules.cv.infrastructure.persistence.models.tables.cv_file import CvFileModel
from shared.infrastructure.persistence.repositories.sqlactive import (
    SQLActiveRepository,
)


class SQLCvFileRepository(
    SQLActiveRepository[CvFile, CvFileModel], CvFileRepositoryABC
):
    @property
    def model_class(self) -> type[CvFileModel]:
        return CvFileModel

    def _apply_update(self, model: CvFileModel, entity: CvFile) -> None:  # type: ignore[override]
        model.cv_id = entity.cv_id
        model.file_name = entity.file_name
        model.file_path = entity.file_path
        model.file_type = entity.file_type
        model.file_size = entity.file_size
        model.extracted_text = entity.extracted_text
        model.extraction_report = entity.extraction_report
        model.processing_status = entity.processing_status
        model.is_primary = entity.is_primary

    async def all_by_cv(self, cv_id: UUID) -> list[CvFile]:
        models = await CvFileModel.filter(cv_id=cv_id).all()
        return [m.to_entity() for m in models]
