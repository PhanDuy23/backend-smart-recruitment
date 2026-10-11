from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from modules.cv.domain.entities import WorkExperience
from modules.cv.domain.enums import EmploymentType
from modules.cv.infrastructure.persistence.models.orm import BaseModel


class WorkExperienceModel(BaseModel):
    __tablename__ = 'work_experiences'

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    cv_id: Mapped[UUID] = mapped_column(
        ForeignKey('cvs.id', ondelete='CASCADE'), nullable=False, index=True
    )
    company_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    position: Mapped[str | None] = mapped_column(String(255), nullable=True)
    employment_type: Mapped[EmploymentType | None] = mapped_column(
        Enum(EmploymentType), nullable=True
    )
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    start_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    end_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_current: Mapped[bool] = mapped_column(nullable=False, default=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    responsibilities: Mapped[str | None] = mapped_column(Text, nullable=True)
    achievements: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[UUID | None] = mapped_column(nullable=True)
    updated_by: Mapped[UUID | None] = mapped_column(nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    cv: Mapped['CvModel'] = relationship(  # noqa: F821
        'CvModel',
        back_populates='work_experiences',
        lazy='select',
    )

    def to_entity(self) -> WorkExperience:
        return WorkExperience(
            id=self.id,
            tenant_id=self.tenant_id,
            cv_id=self.cv_id,
            company_name=self.company_name,
            position=self.position,
            employment_type=self.employment_type,
            location=self.location,
            start_date=self.start_date.timestamp() if self.start_date else None,
            end_date=self.end_date.timestamp() if self.end_date else None,
            is_current=self.is_current,
            description=self.description,
            responsibilities=self.responsibilities,
            achievements=self.achievements,
            created_by=self.created_by,
            updated_by=self.updated_by,
            created_at=self.created_at.timestamp(),
            updated_at=self.updated_at.timestamp(),
        )

    @classmethod
    def from_entity(cls, entity: WorkExperience) -> 'WorkExperienceModel':
        return cls(
            id=entity.id,
            tenant_id=entity.tenant_id,
            cv_id=entity.cv_id,
            company_name=entity.company_name,
            position=entity.position,
            employment_type=entity.employment_type,
            location=entity.location,
            start_date=(
                datetime.fromtimestamp(entity.start_date, tz=UTC)
                if entity.start_date
                else None
            ),
            end_date=(
                datetime.fromtimestamp(entity.end_date, tz=UTC)
                if entity.end_date
                else None
            ),
            is_current=entity.is_current,
            description=entity.description,
            responsibilities=entity.responsibilities,
            achievements=entity.achievements,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
        )
