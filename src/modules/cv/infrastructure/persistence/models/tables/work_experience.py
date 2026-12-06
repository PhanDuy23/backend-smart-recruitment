from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from modules.cv.domain.entities import WorkExperience
from modules.cv.domain.enums import EmploymentType
from modules.cv.domain.value_objects import DepthEvaluation
from modules.cv.infrastructure.persistence.models.orm import BaseModel


class WorkExperienceModel(BaseModel):
    __tablename__ = 'work_experiences'

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)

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

    # ── cv_structured v2 ──────────────────────────────────────────────────────
    duration_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    skills_canonical: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    domains: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    technical_focus: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    depth_evaluation: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    cv: Mapped['CvModel'] = relationship(  # noqa: F821
        'CvModel',
        back_populates='work_experiences',
        lazy='select',
    )

    def to_entity(self) -> WorkExperience:
        depth = (
            DepthEvaluation(**self.depth_evaluation)
            if self.depth_evaluation else None
        )
        return WorkExperience(
            id=self.id,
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
            duration_months=self.duration_months,
            skills_canonical=self.skills_canonical or [],
            domains=self.domains or [],
            technical_focus=self.technical_focus or [],
            depth_evaluation=depth,
            created_by=self.created_by,
            updated_by=self.updated_by,
            created_at=self.created_at.timestamp(),
            updated_at=self.updated_at.timestamp(),
        )

    @classmethod
    def from_entity(cls, entity: WorkExperience) -> 'WorkExperienceModel':
        import dataclasses
        return cls(
            id=entity.id,
            cv_id=entity.cv_id,
            company_name=entity.company_name,
            position=entity.position,
            employment_type=entity.employment_type,
            location=entity.location,
            start_date=(
                datetime.fromtimestamp(max(entity.start_date, 0.0), tz=UTC)
                if entity.start_date else None
            ),
            end_date=(
                datetime.fromtimestamp(max(entity.end_date, 0.0), tz=UTC)
                if entity.end_date else None
            ),
            is_current=entity.is_current,
            description=entity.description,
            responsibilities=entity.responsibilities,
            achievements=entity.achievements,
            duration_months=entity.duration_months,
            skills_canonical=entity.skills_canonical,
            domains=entity.domains,
            technical_focus=entity.technical_focus,
            depth_evaluation=(
                dataclasses.asdict(entity.depth_evaluation)
                if entity.depth_evaluation else None
            ),
            created_by=entity.created_by,
            updated_by=entity.updated_by,
        )
