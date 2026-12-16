"""Shared value objects và enums dùng chung trong toàn bộ module job_description."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# ---------------------------------------------------------------------------
# Literals / Enums
# ---------------------------------------------------------------------------

JdStatus = Literal[
    'DRAFT',
    'PENDING_COMPLETION',
    'COMPLETED',
    'APPROVED',
    'REJECTED',
    'REQUESTED_CHANGES',
]

# Các trạng thái HR được phép chuyển qua UpdateStatusRequest
HrTransitionStatus = Literal['COMPLETED', 'APPROVED', 'REJECTED', 'REQUESTED_CHANGES']

ParseStatus = Literal['PENDING', 'PARSED', 'VERIFIED_BY_HR', 'FAILED']

EmploymentType = Literal['FULL_TIME', 'PART_TIME', 'INTERNSHIP', 'CONTRACT', 'FREELANCE']

WorkMode = Literal['ONSITE', 'HYBRID', 'REMOTE']

Proficiency = Literal['basic', 'working', 'strong']

RequiredDegree = Literal['none', 'college', 'bachelor', 'master', 'phd']

LanguageRequirementType = Literal[
    'required', 'preferred_communication', 'preferred_reading', 'none'
]

# ---------------------------------------------------------------------------
# Nested value objects — dùng trong cả request lẫn response
# ---------------------------------------------------------------------------


class WorkplaceDTO(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    employment_type: EmploymentType | None = None
    work_mode: WorkMode | None = None
    work_location: str | None = Field(default=None, max_length=2000)


class ExperienceRangeDTO(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    min_experience_months: int | None = Field(default=None, ge=0)
    max_experience_months: int | None = Field(default=None, ge=0)


class MustHaveSkillDTO(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    canonical: str = Field(min_length=1, max_length=100)
    min_proficiency: Proficiency | None = None


class SkillOrGroupDTO(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    group_name: str = Field(min_length=1, max_length=100)
    min_match: int = Field(default=1, ge=1, le=10)
    options: list[list[str]] = Field(min_length=1, max_length=20)


class NiceToHaveSkillDTO(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    canonical: str = Field(min_length=1, max_length=100)


class SkillsConfigDTO(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    must_have_skills: list[MustHaveSkillDTO] = Field(default_factory=list, max_length=100)
    nice_to_have_skills: list[NiceToHaveSkillDTO] = Field(default_factory=list, max_length=100)
    skill_or_groups: list[SkillOrGroupDTO] = Field(default_factory=list, max_length=20)


class EducationRequirementDTO(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    required_degree: RequiredDegree = 'none'
    preferred_majors: list[str] = Field(default_factory=list, max_length=20)
    is_strict: bool = False


class LanguageRequirementDTO(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    language: str = Field(min_length=1, max_length=100)
    requirement_type: LanguageRequirementType = 'none'
    min_level: str | None = Field(default=None, max_length=100)


class CertificationsRequirementDTO(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    required: list[str] = Field(default_factory=list, max_length=20)
    preferred: list[str] = Field(default_factory=list, max_length=20)


class ScoringWeightsDTO(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    tech_skills: float = Field(default=0.30, ge=0.0, le=1.0)
    experience_depth: float = Field(default=0.35, ge=0.0, le=1.0)
    domain_semantic: float = Field(default=0.15, ge=0.0, le=1.0)
    education: float = Field(default=0.10, ge=0.0, le=1.0)
    language_cert: float = Field(default=0.10, ge=0.0, le=1.0)


class ContactInfoDTO(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    contact_email: str | None = Field(default=None, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=30)
    application_instructions: str | None = Field(default=None, max_length=10000)
