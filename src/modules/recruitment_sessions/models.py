from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from core.persistence.orm import AppBase
from modules.users.infrastructure.persistence.models.orm import UserModel


class JobsAuxTableBase(DeclarativeBase):
    """Use AppBase.metadata but not sqlactive TimestampMixin (some JD tables have no updated_at)."""

    __abstract__ = True
    metadata = AppBase.metadata


class JobDescriptionModel(AppBase):
    __tablename__ = 'job_descriptions'
    __table_args__ = (
        CheckConstraint(
            "status IN ('DRAFT', 'PENDING_COMPLETION', 'COMPLETED', 'PENDING_HR', 'PENDING', 'APPROVED', 'REJECTED', 'REQUESTED_CHANGES')",
            name='jd_status',
        ),
        CheckConstraint(
            'min_experience_months IS NULL OR min_experience_months >= 0',
            name='jd_experience',
        ),
        CheckConstraint(
            "work_mode IS NULL OR work_mode IN ('ONSITE','HYBRID','REMOTE')",
            name='jd_work_mode',
        ),
        CheckConstraint(
            "employment_type IS NULL OR employment_type IN ('FULL_TIME','PART_TIME','INTERNSHIP','CONTRACT','FREELANCE')",
            name='jd_employment_type',
        ),
        CheckConstraint("jsonb_typeof(skills) = 'array'", name='jd_skills_array'),
        CheckConstraint(
            "parse_status IN ('PENDING', 'PARSED', 'VERIFIED_BY_HR', 'FAILED')",
            name='ck_job_descriptions_parse_status',
        ),
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text('gen_random_uuid()')
    )
    role: Mapped[str] = mapped_column(String(255))
    level: Mapped[str] = mapped_column(String(50))
    skills: Mapped[list[str]] = mapped_column(JSONB)
    description: Mapped[str] = mapped_column(Text)
    required_experience: Mapped[str] = mapped_column(Text)
    contact_email: Mapped[str | None] = mapped_column(String(255))
    contact_phone: Mapped[str | None] = mapped_column(String(30))
    application_instructions: Mapped[str | None] = mapped_column(Text)
    benefits: Mapped[str | None] = mapped_column(Text)
    employment_type: Mapped[str | None] = mapped_column(String(30))
    work_location: Mapped[str | None] = mapped_column(Text)
    work_mode: Mapped[str | None] = mapped_column(String(20))
    min_experience_months: Mapped[int | None] = mapped_column(Integer)
    max_experience_months: Mapped[int | None] = mapped_column(Integer)
    must_have_skills: Mapped[list] = mapped_column(JSONB, server_default='[]')
    nice_to_have_skills: Mapped[list] = mapped_column(JSONB, server_default='[]')
    skill_or_groups: Mapped[list] = mapped_column(JSONB, server_default='[]')
    domains: Mapped[list] = mapped_column(JSONB, server_default='[]')
    technical_focus: Mapped[list] = mapped_column(JSONB, server_default='[]')
    education: Mapped[dict] = mapped_column(JSONB, server_default='{}')
    languages: Mapped[list] = mapped_column(JSONB, server_default='[]')
    certifications: Mapped[dict] = mapped_column(JSONB, server_default='{}')
    parse_status: Mapped[str] = mapped_column(String(30), server_default='PENDING')
    scoring_weights: Mapped[dict] = mapped_column(
        JSONB,
        server_default='{"tech_skills":0.30,"experience_depth":0.35,"domain_semantic":0.15,"education":0.10,"language_cert":0.10}',
    )
    status: Mapped[str] = mapped_column(String(30), server_default='DRAFT')
    reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[UUID] = mapped_column(
        ForeignKey(UserModel.id, ondelete='RESTRICT'),
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )


class RecruitmentSessionModel(AppBase):
    __tablename__ = 'recruitment_sessions'
    __table_args__ = (
        CheckConstraint("status IN ('OPEN', 'CLOSED')", name='session_status'),
        CheckConstraint('headcount > 0', name='session_headcount'),
        CheckConstraint(
            '(salary_min IS NULL OR salary_min >= 0) AND (salary_max IS NULL OR salary_max >= 0) AND (salary_min IS NULL OR salary_max IS NULL OR salary_max >= salary_min)',
            name='session_salary',
        ),
        CheckConstraint(
            '(currency IS NULL OR (length(currency) = 3 AND currency = upper(currency))) AND ((salary_min IS NULL AND salary_max IS NULL) OR currency IS NOT NULL)',
            name='session_currency',
        ),
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text('gen_random_uuid()')
    )
    intake_code: Mapped[str | None] = mapped_column(String(40), unique=True)
    application_email: Mapped[str | None] = mapped_column(String(255), unique=True)
    jd_id: Mapped[UUID] = mapped_column(
        ForeignKey('job_descriptions.id', ondelete='RESTRICT'),
        index=True,
    )
    hiring_manager_id: Mapped[UUID] = mapped_column(
        ForeignKey(UserModel.id, ondelete='RESTRICT'),
        index=True,
    )
    headcount: Mapped[int] = mapped_column(Integer, server_default='1')
    hired_count: Mapped[int] = mapped_column(Integer, server_default='0')
    salary_min: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    salary_max: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    currency: Mapped[str | None] = mapped_column(String(3))
    department_id: Mapped[UUID | None]
    assigned_hr_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(UserModel.id, ondelete='SET NULL'),
        index=True,
    )
    sla_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    application_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    status: Mapped[str] = mapped_column(String(10), server_default='OPEN')
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )
    # Recruiter relevance labels (0–3) per CV for thesis ranking evaluation
    ranking_eval_labels_json: Mapped[list | None] = mapped_column(JSONB(), nullable=True)


class JdApprovalEventModel(JobsAuxTableBase):
    __tablename__ = 'jd_approval_events'
    __table_args__ = (
        CheckConstraint(
            "action IN ('SUBMITTED','RECRUITMENT_INFO_UPDATED','COMPLETED','APPROVED','REJECTED','REQUESTED_CHANGES')",
            name='approval_action',
        ),
    )
    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text('gen_random_uuid()')
    )
    jd_id: Mapped[UUID] = mapped_column(
        ForeignKey('job_descriptions.id', ondelete='RESTRICT'), index=True
    )
    actor_id: Mapped[UUID] = mapped_column(
        ForeignKey(UserModel.id, ondelete='RESTRICT'), index=True
    )
    action: Mapped[str] = mapped_column(String(30))
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


# Backwards compat (migrations/tests): old `DeclarativeBase` was named Base
Base = AppBase
