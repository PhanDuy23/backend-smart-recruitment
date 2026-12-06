from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from modules.cv.domain.entities import Education
from modules.cv.infrastructure.persistence.models.orm import BaseModel


class EducationModel(BaseModel):
    __tablename__ = 'educations'

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)

    cv_id: Mapped[UUID] = mapped_column(
        ForeignKey('cvs.id', ondelete='CASCADE'), nullable=False, index=True
    )
    institution: Mapped[str | None] = mapped_column(String(255), nullable=True)
    degree: Mapped[str | None] = mapped_column(String(255), nullable=True)
    field_of_study: Mapped[str | None] = mapped_column(String(255), nullable=True)
    start_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    end_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    gpa: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[UUID | None] = mapped_column(nullable=True)
    updated_by: Mapped[UUID | None] = mapped_column(nullable=True)

    # ── cv_structured v2 ──────────────────────────────────────────────────────
    is_tech_major: Mapped[bool] = mapped_column(nullable=False, default=False)
    gpa_scale: Mapped[Decimal | None] = mapped_column(Numeric(4, 1), nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    cv: Mapped['CvModel'] = relationship(  # noqa: F821
        'CvModel',
        back_populates='educations',
        lazy='select',
    )

    def to_entity(self) -> Education:
        return Education(
            id=self.id,
            cv_id=self.cv_id,
            institution=self.institution,
            degree=self.degree,
            field_of_study=self.field_of_study,
            start_date=self.start_date.timestamp() if self.start_date else None,
            end_date=self.end_date.timestamp() if self.end_date else None,
            gpa=self.gpa,
            description=self.description,
            is_tech_major=self.is_tech_major,
            gpa_scale=float(self.gpa_scale) if self.gpa_scale is not None else None,
            created_by=self.created_by,
            updated_by=self.updated_by,
            created_at=self.created_at.timestamp(),
            updated_at=self.updated_at.timestamp(),
        )

    @classmethod
    def from_entity(cls, entity: Education) -> 'EducationModel':
        return cls(
            id=entity.id,
            cv_id=entity.cv_id,
            institution=entity.institution,
            degree=entity.degree,
            field_of_study=entity.field_of_study,
            start_date=(
                datetime.fromtimestamp(max(entity.start_date, 0.0), tz=UTC)
                if entity.start_date else None
            ),
            end_date=(
                datetime.fromtimestamp(max(entity.end_date, 0.0), tz=UTC)
                if entity.end_date else None
            ),
            gpa=entity.gpa,
            description=entity.description,
            is_tech_major=entity.is_tech_major,
            gpa_scale=entity.gpa_scale,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
        )
