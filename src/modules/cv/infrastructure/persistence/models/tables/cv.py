from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import Integer, DateTime, Enum, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from modules.cv.domain.entities import Cv
from modules.cv.domain.enums import CvProcessingStatus, CvStatus
from modules.cv.infrastructure.persistence.models.orm import BaseModel


def _cv_status_db_values(enum_cls: type[CvStatus]) -> list[str]:
    # All CvStatus values are uppercase and match their DB enum labels directly.
    return [member.value for member in enum_cls]


class CvModel(BaseModel):
    __tablename__ = 'cvs'

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)

    candidate_id: Mapped[UUID] = mapped_column(
        ForeignKey('candidates.id', ondelete='CASCADE'), nullable=False
    )
    recruitment_session_id: Mapped[UUID] = mapped_column(
        ForeignKey('recruitment_sessions.id', ondelete='RESTRICT'),
        nullable=False,
        index=True,
    )
    cv_level_id: Mapped[UUID | None] = mapped_column(
        ForeignKey('cv_levels.id', ondelete='SET NULL'), nullable=True
    )
    level: Mapped[str | None] = mapped_column(String(50), nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    interview_schedule: Mapped[str | None] = mapped_column(
        String(2000), nullable=True
    )
    interview_mode: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )
    interview_location: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )
    total_months_of_experience: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    processing_status: Mapped[CvProcessingStatus] = mapped_column(
        Enum(CvProcessingStatus),
        nullable=False,
        default=CvProcessingStatus.PENDING,
    )
    status: Mapped[CvStatus] = mapped_column(
        Enum(CvStatus, values_callable=_cv_status_db_values),
        nullable=False,
        default=CvStatus.DRAFT,
    )
    error_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[UUID | None] = mapped_column(nullable=True)
    updated_by: Mapped[UUID | None] = mapped_column(nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, default=None
    )
    cv_structured_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    extraction_baseline_json: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True
    )

    # ── cv_structured v2 aggregates ──────────────────────────────────────────
    experience_stats: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    proven_skills: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    red_flags: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # ── Scoring ───────────────────────────────────────────────────────────────
    # final_score: điểm tổng (NUMERIC) — dùng để sort/filter, có index
    # score:       toàn bộ ScoringResult (JSONB) — dùng để hiển thị breakdown
    final_score: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), nullable=True, index=True
    )
    score: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    candidate: Mapped['CandidateModel'] = relationship(  # noqa: F821
        'CandidateModel',
        back_populates='cvs',
        lazy='select',
    )
    files: Mapped[list['CvFileModel']] = relationship(  # noqa: F821
        'CvFileModel',
        back_populates='cv',
        lazy='selectin',
        cascade='all, delete-orphan',
    )
    work_experiences: Mapped[list['WorkExperienceModel']] = relationship(  # noqa: F821
        'WorkExperienceModel',
        back_populates='cv',
        lazy='selectin',
        cascade='all, delete-orphan',
    )
    educations: Mapped[list['EducationModel']] = relationship(  # noqa: F821
        'EducationModel',
        back_populates='cv',
        lazy='selectin',
        cascade='all, delete-orphan',
    )
    projects: Mapped[list['ProjectModel']] = relationship(  # noqa: F821
        'ProjectModel',
        back_populates='cv',
        lazy='selectin',
        cascade='all, delete-orphan',
    )
    certificates: Mapped[list['CertificateModel']] = relationship(  # noqa: F821
        'CertificateModel',
        back_populates='cv',
        lazy='selectin',
        cascade='all, delete-orphan',
    )
    cv_skills: Mapped[list['CvSkillModel']] = relationship(  # noqa: F821
        'CvSkillModel',
        back_populates='cv',
        lazy='selectin',
        cascade='all, delete-orphan',
    )
    cv_languages: Mapped[list['CvLanguageModel']] = relationship(  # noqa: F821
        'CvLanguageModel',
        back_populates='cv',
        lazy='selectin',
        cascade='all, delete-orphan',
    )

    def to_entity(self) -> Cv:
        return Cv(
            id=self.id,
            candidate_id=self.candidate_id,
            recruitment_session_id=self.recruitment_session_id,
            cv_level_id=self.cv_level_id,
            level=self.level,
            title=self.title,
            summary=self.summary,
            note=self.note,
            interview_schedule=self.interview_schedule,
            interview_mode=self.interview_mode,
            interview_location=self.interview_location,
            total_months_of_experience=self.total_months_of_experience,
            processing_status=self.processing_status,
            status=self.status,
            error_reason=self.error_reason,
            created_by=self.created_by,
            updated_by=self.updated_by,
            deleted_at=self.deleted_at.timestamp() if self.deleted_at else None,
            created_at=self.created_at.timestamp(),
            updated_at=self.updated_at.timestamp(),
            cv_structured_json=self.cv_structured_json,
            extraction_baseline_json=self.extraction_baseline_json,
            experience_stats=self.experience_stats,
            proven_skills=self.proven_skills or [],
            red_flags=self.red_flags,
            final_score=self.final_score,
            score=self.score,
        )

    @classmethod
    def from_entity(cls, entity: Cv) -> 'CvModel':
        return cls(
            id=entity.id,
            candidate_id=entity.candidate_id,
            recruitment_session_id=entity.recruitment_session_id,
            cv_level_id=entity.cv_level_id,
            level=entity.level,
            title=entity.title,
            summary=entity.summary,
            note=entity.note,
            interview_schedule=entity.interview_schedule,
            interview_mode=entity.interview_mode,
            interview_location=entity.interview_location,
            total_months_of_experience=entity.total_months_of_experience,
            processing_status=entity.processing_status,
            status=entity.status,
            error_reason=entity.error_reason,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
            deleted_at=(
                datetime.fromtimestamp(entity.deleted_at, tz=UTC)
                if entity.deleted_at
                else None
            ),
            cv_structured_json=entity.cv_structured_json,
            extraction_baseline_json=entity.extraction_baseline_json,
        )
