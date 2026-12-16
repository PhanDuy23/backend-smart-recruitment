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
    SkillOrGroupDTO,
    WorkplaceDTO,
)


class SkillsConfigResponseDTO(BaseModel):
    """Skills trong response — cấu trúc must/nice_to_have thay cho flat list cũ."""

    model_config = ConfigDict(from_attributes=True)

    must_have_skills: list[MustHaveSkillDTO] = Field(default_factory=list)
    nice_to_have_skills: list[NiceToHaveSkillDTO] = Field(default_factory=list)
    skill_or_groups: list[SkillOrGroupDTO] = Field(default_factory=list)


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


class AutoFillJdResponse(BaseModel):
    """Response của POST /auto-fill — chỉ chứa dữ liệu trích xuất từ LLM.

    Không có id, status, scoring_weights, contact_info, ... vì chưa lưu DB.
    """

    model_config = ConfigDict(str_strip_whitespace=True)

    role: str
    level: str | None = None
    workplace: WorkplaceDTO
    experience_range: ExperienceRangeDTO
    skills_config: SkillsConfigResponseDTO
    domains: list[str] = Field(default_factory=list)
    technical_focus: list[str] = Field(default_factory=list)
    education: EducationRequirementDTO
    languages: list[LanguageRequirementDTO] = Field(default_factory=list)
    certifications: CertificationsRequirementDTO


class JdSummaryResponse(BaseModel):
    """Rút gọn — dùng trong danh sách hoặc nested response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: str
    level: str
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
