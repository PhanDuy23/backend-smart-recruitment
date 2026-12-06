from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from modules.cv.domain.entities import Project
from modules.cv.domain.value_objects import DepthEvaluation
from modules.cv.infrastructure.persistence.models.orm import BaseModel


class ProjectModel(BaseModel):
    __tablename__ = 'projects'

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)

    cv_id: Mapped[UUID] = mapped_column(
        ForeignKey('cvs.id', ondelete='CASCADE'), nullable=False, index=True
    )
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    role: Mapped[str | None] = mapped_column(String(255), nullable=True)
    start_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    end_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    team_size: Mapped[int | None] = mapped_column(nullable=True)
    responsibilities: Mapped[str | None] = mapped_column(Text, nullable=True)
    achievements: Mapped[str | None] = mapped_column(Text, nullable=True)
    project_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    github_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by: Mapped[UUID | None] = mapped_column(nullable=True)
    updated_by: Mapped[UUID | None] = mapped_column(nullable=True)

    # ── cv_structured v2 ──────────────────────────────────────────────────────
    duration_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    has_public_repo: Mapped[bool] = mapped_column(nullable=False, default=False)
    skills_canonical: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    domains: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    technical_focus: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    depth_evaluation: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    cv: Mapped['CvModel'] = relationship(  # noqa: F821
        'CvModel',
        back_populates='projects',
        lazy='select',
    )

    def to_entity(self) -> Project:
        depth = (
            DepthEvaluation(**self.depth_evaluation)
            if self.depth_evaluation else None
        )
        return Project(
            id=self.id,
            cv_id=self.cv_id,
            name=self.name,
            description=self.description,
            role=self.role,
            start_date=self.start_date.timestamp() if self.start_date else None,
            end_date=self.end_date.timestamp() if self.end_date else None,
            team_size=self.team_size,
            responsibilities=self.responsibilities,
            achievements=self.achievements,
            project_url=self.project_url,
            github_url=self.github_url,
            duration_months=self.duration_months,
            has_public_repo=self.has_public_repo,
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
    def from_entity(cls, entity: Project) -> 'ProjectModel':
        import dataclasses
        return cls(
            id=entity.id,
            cv_id=entity.cv_id,
            name=entity.name,
            description=entity.description,
            role=entity.role,
            start_date=(
                datetime.fromtimestamp(max(entity.start_date, 0.0), tz=UTC)
                if entity.start_date else None
            ),
            end_date=(
                datetime.fromtimestamp(max(entity.end_date, 0.0), tz=UTC)
                if entity.end_date else None
            ),
            team_size=entity.team_size,
            responsibilities=entity.responsibilities,
            achievements=entity.achievements,
            project_url=entity.project_url,
            github_url=entity.github_url,
            duration_months=entity.duration_months,
            has_public_repo=entity.has_public_repo,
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
