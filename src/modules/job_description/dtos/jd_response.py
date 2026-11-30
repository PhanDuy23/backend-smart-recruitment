"""Response DTOs cho Job Description."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from .common import (
    CertificationsRequirementDTO,
    ContactInfoDTO,
    EducationRequirementDTO,
    ExperienceRangeDTO,
    JdStatus,
    LanguageRequirementDTO,
    MustHaveSkillDTO,
    NiceToHaveSkillDTO,
    ParseStatus,
    ScoringWeightsDTO,
    WorkplaceDTO,
)


class SkillsConfigResponseDTO(BaseModel):
    """Skills trong response — thêm flat `skills` list để tương thích ngược."""

    model_config = ConfigDict(from_attributes=True)

    must_have_skills: list[MustHaveSkillDTO] = Field(default_factory=list)
    nice_to_have_skills: list[NiceToHaveSkillDTO] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)


class JdResponse(BaseModel):
    """Full response cho một Job Description."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: str
    level: str

    workplace: WorkplaceDTO
    experience_range: ExperienceRangeDTO
    skills_config: SkillsConfigResponseDTO

    domains: list[str] = Field(default_factory=list)
    technical_focus: list[str] = Field(default_factory=list)

    description: str
    required_experience: str
    benefits: str | None = None

    education: EducationRequirementDTO
    languages: list[LanguageRequirementDTO] = Field(default_factory=list)
    certifications: CertificationsRequirementDTO
    scoring_weights: ScoringWeightsDTO
    contact_info: ContactInfoDTO

    status: JdStatus
    parse_status: ParseStatus
    reason: str | None = None

    created_by: UUID
    created_at: datetime
    updated_at: datetime


class JdSummaryResponse(BaseModel):
    """Rút gọn — dùng trong danh sách hoặc nested response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: str
    level: str
    skills: list[str] = Field(default_factory=list)
    work_mode: str | None = None
    work_location: str | None = None
    employment_type: str | None = None
    min_experience_months: int | None = None
    max_experience_months: int | None = None
    domains: list[str] = Field(default_factory=list)
    status: JdStatus
    parse_status: ParseStatus
    created_at: datetime
    updated_at: datetime


class JdApprovalHistoryItem(BaseModel):
    """Một dòng trong lịch sử duyệt JD."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    jd_id: UUID
    actor_id: UUID
    actor_name: str | None = None
    action: str
    reason: str | None = None
    changes: dict | None = None
    created_at: datetime
