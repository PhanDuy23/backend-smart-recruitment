from typing import Any
from uuid import UUID

from sqlalchemy import select

from modules.cv.domain.entities.cv_file import CvFile
from modules.cv.domain.interfaces.cv_file_repository import CvFileRepositoryABC
from modules.cv.infrastructure.persistence.models.tables.cv_file import CvFileModel
from modules.notifications.events import notify_extraction
from shared.infrastructure.persistence.repositories.sqlactive import (
    SQLActiveRepository,
)


class SQLCvFileRepository(
    SQLActiveRepository[CvFile, CvFileModel], CvFileRepositoryABC
):
    @property
    def model_class(self) -> type[CvFileModel]:
        return CvFileModel

    async def update(self, entity: CvFile, **_kwargs: Any) -> CvFile | None:
        async with self._conn.async_sessionmaker() as session, session.begin():
            model = (
                await session.execute(
                    select(CvFileModel)
                    .where(CvFileModel.id == entity.id)
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if model is None:
                return None
            previous_status = model.processing_status
            self._apply_update(model, entity)
            await notify_extraction(session, model, previous_status)
            await session.flush()
            await session.refresh(model)
            return model.to_entity()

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
