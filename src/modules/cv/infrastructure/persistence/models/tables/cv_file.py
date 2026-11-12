from uuid import UUID, uuid4

from sqlalchemy import JSON, Enum, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import ENUM
from sqlalchemy.orm import Mapped, mapped_column, relationship

from modules.cv.domain.entities import CvFile
from modules.cv.domain.enums import CvFileType, CvProcessingStatus
from modules.cv.infrastructure.persistence.models.orm import BaseModel


class CvFileModel(BaseModel):
    __tablename__ = 'cv_files'

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    cv_id: Mapped[UUID] = mapped_column(
        ForeignKey('cvs.id', ondelete='CASCADE'), nullable=False, index=True
    )

    file_name: Mapped[str] = mapped_column(String(500), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    file_type: Mapped[CvFileType] = mapped_column(Enum(CvFileType), nullable=False)
    file_size: Mapped[int] = mapped_column(nullable=False)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    extraction_report: Mapped[dict | None] = mapped_column(
        JSON().with_variant(JSONB, 'postgresql'), nullable=True
    )
    processing_status: Mapped[CvProcessingStatus] = mapped_column(
        ENUM(CvProcessingStatus, create_type=False),
        nullable=False,
        default=CvProcessingStatus.PENDING,
    )
    is_primary: Mapped[bool] = mapped_column(nullable=False, default=False)
    created_by: Mapped[UUID | None] = mapped_column(nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    cv: Mapped['CvModel'] = relationship(  # noqa: F821
        'CvModel',
        back_populates='files',
        lazy='select',
    )

    def to_entity(self) -> CvFile:
        return CvFile(
            id=self.id,
            cv_id=self.cv_id,
            file_name=self.file_name,
            file_path=self.file_path,
            file_type=self.file_type,
            file_size=self.file_size,
            extracted_text=self.extracted_text,
            extraction_report=self.extraction_report,
            processing_status=self.processing_status,
            is_primary=self.is_primary,
            created_by=self.created_by,
            created_at=self.created_at.timestamp(),
            updated_at=self.updated_at.timestamp(),
        )

    @classmethod
    def from_entity(cls, entity: CvFile) -> 'CvFileModel':
        return cls(
            id=entity.id,
            cv_id=entity.cv_id,
            file_name=entity.file_name,
            file_path=entity.file_path,
            file_type=entity.file_type,
            file_size=entity.file_size,
            extracted_text=entity.extracted_text,
            extraction_report=entity.extraction_report,
            processing_status=entity.processing_status,
            is_primary=entity.is_primary,
            created_by=entity.created_by,
        )
