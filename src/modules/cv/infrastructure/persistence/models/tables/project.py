from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from modules.cv.domain.entities import Project
from modules.cv.infrastructure.persistence.models.orm import BaseModel


class ProjectModel(BaseModel):
    __tablename__ = 'projects'

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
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

    # ── Relationships ──────────────────────────────────────────────────────────
    cv: Mapped['CvModel'] = relationship(  # noqa: F821
        'CvModel',
        back_populates='projects',
        lazy='select',
    )

    def to_entity(self) -> Project:
        return Project(
            id=self.id,
            tenant_id=self.tenant_id,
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
            created_by=self.created_by,
            updated_by=self.updated_by,
            created_at=self.created_at.timestamp(),
            updated_at=self.updated_at.timestamp(),
        )

    @classmethod
    def from_entity(cls, entity: Project) -> 'ProjectModel':
        return cls(
            id=entity.id,
            tenant_id=entity.tenant_id,
            cv_id=entity.cv_id,
            name=entity.name,
            description=entity.description,
            role=entity.role,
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
            team_size=entity.team_size,
            responsibilities=entity.responsibilities,
            achievements=entity.achievements,
            project_url=entity.project_url,
            github_url=entity.github_url,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
        )
