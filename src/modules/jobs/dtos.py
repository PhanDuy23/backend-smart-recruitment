from decimal import Decimal
import re
from typing import Literal
from uuid import UUID
from datetime import datetime
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

JdStatus = Literal[
    'DRAFT',
    'PENDING_COMPLETION',
    'COMPLETED',
    'PENDING_HR',
    'PENDING',
    'APPROVED',
    'REJECTED',
    'REQUESTED_CHANGES',
]


class CreateJd(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    role: str = Field(min_length=1, max_length=255)
    level: str = Field(default='', max_length=50)
    skills: list[str] = Field(default_factory=list, max_length=100)
    description: str = Field(default='', max_length=20000)
    required_experience: str = Field(default='', max_length=10000)
    min_experience_months: int | None = Field(default=None, ge=0, strict=True)

    @field_validator('skills')
    @classmethod
    def normalize_skills(cls, value):
        skills = [s.strip() for s in value]
        if any(not s or len(s) > 100 for s in skills):
            raise ValueError('Each skill must contain 1-100 non-whitespace characters.')
        return list(dict.fromkeys(skills))


class UpdateJd(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    role: str | None = Field(default=None, min_length=1, max_length=255)
    level: str | None = Field(default=None, max_length=50)
    skills: list[str] | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=20000)
    required_experience: str | None = Field(default=None, max_length=10000)
    min_experience_months: int | None = Field(default=None, ge=0, strict=True)

    @field_validator('skills')
    @classmethod
    def normalize_skills(cls, value):
        return CreateJd.normalize_skills(value) if value is not None else value

    @model_validator(mode='after')
    def check_patch(self):
        if not self.model_fields_set:
            raise ValueError('Provide at least one field to update.')
        if any(
            getattr(self, key) is None
            for key in self.model_fields_set
            if key != 'min_experience_months'
        ):
            raise ValueError('JD content cannot be null.')
        return self


class JdResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    role: str
    level: str
    skills: list[str]
    description: str
    required_experience: str
    min_experience_months: int | None
    status: JdStatus
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    contact_email: str | None = None
    contact_phone: str | None = None
    application_instructions: str | None = None
    benefits: str | None
    employment_type: str | None
    work_location: str | None
    work_mode: str | None
    reason: str | None


class RecruitmentInfoUpdate(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    benefits: str | None = Field(default=None, max_length=20000)
    employment_type: (
        Literal['FULL_TIME', 'PART_TIME', 'INTERNSHIP', 'CONTRACT', 'FREELANCE'] | None
    ) = None
    work_mode: Literal['ONSITE', 'HYBRID', 'REMOTE'] | None = None
    work_location: str | None = Field(default=None, max_length=2000)
    contact_email: EmailStr | None = Field(default=None, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=30)
    application_instructions: str | None = Field(default=None, max_length=10000)

    @field_validator('*', mode='before')
    @classmethod
    def trim_optional(cls, value):
        return value.strip() or None if isinstance(value, str) else value

    @field_validator('contact_phone')
    @classmethod
    def check_phone(cls, value):
        if value is None:
            return value
        import re

        if (
            not re.fullmatch(r'\+?[0-9 ().-]+', value)
            or not 7 <= sum(c.isdigit() for c in value) <= 15
        ):
            raise ValueError(
                'Contact phone must contain 7-15 digits, with optional +, spaces, brackets or separators.'
            )
        return value

    @model_validator(mode='after')
    def nonempty_patch(self):
        if not self.model_fields_set:
            raise ValueError('Provide at least one recruitment information field.')
        return self


class ApproveJdRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    reason: str | None = Field(default=None, max_length=2000)


class RejectJdRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    reason: str = Field(min_length=1, max_length=2000)


class RequestChangesJdRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    reason: str = Field(min_length=1, max_length=2000)


class CreateSessionRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    jd_id: UUID
    hiring_manager_id: UUID | None = None
    assigned_hr_id: UUID | None = None
    department_id: UUID | None = None
    intake_code: str | None = Field(default=None, max_length=40)
    headcount: int = Field(default=1, gt=0)
    salary_min: Decimal | None = Field(default=None, ge=0)
    salary_max: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=3)
    sla_due_at: datetime | None = None
    application_deadline: datetime | None = None

    @field_validator('intake_code')
    @classmethod
    def validate_intake_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().lower()
        if not cleaned:
            return None
        if not re.fullmatch(r'^[a-z0-9_-]{2,40}$', cleaned):
            raise ValueError(
                'Intake code must be 2-40 lowercase alphanumeric characters, hyphens or underscores.'
            )
        return cleaned

    @field_validator('currency')
    @classmethod
    def validate_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        if len(cleaned) != 3 or not cleaned.isalpha():
            raise ValueError(
                'Currency code must be 3 uppercase letters (e.g. VND, USD).'
            )
        return cleaned

    @model_validator(mode='after')
    def validate_salary_and_currency(self):
        if self.salary_min is not None and self.salary_max is not None:
            if self.salary_max < self.salary_min:
                raise ValueError(
                    'salary_max must be greater than or equal to salary_min.'
                )
        if (
            self.salary_min is not None or self.salary_max is not None
        ) and not self.currency:
            raise ValueError(
                'Currency is required when salary_min or salary_max is set.'
            )
        return self


class UpdateSessionRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    assigned_hr_id: UUID | None = None
    department_id: UUID | None = None
    intake_code: str | None = Field(default=None, max_length=40)
    headcount: int | None = Field(default=None, gt=0)
    salary_min: Decimal | None = Field(default=None, ge=0)
    salary_max: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=3)
    sla_due_at: datetime | None = None
    application_deadline: datetime | None = None

    @field_validator('intake_code')
    @classmethod
    def validate_intake_code(cls, value: str | None) -> str | None:
        return CreateSessionRequest.validate_intake_code(value)

    @field_validator('currency')
    @classmethod
    def validate_currency(cls, value: str | None) -> str | None:
        return CreateSessionRequest.validate_currency(value)

    @model_validator(mode='after')
    def check_update(self):
        if not self.model_fields_set:
            raise ValueError('Provide at least one field to update.')
        if self.salary_min is not None and self.salary_max is not None:
            if self.salary_max < self.salary_min:
                raise ValueError(
                    'salary_max must be greater than or equal to salary_min.'
                )
        if (
            self.salary_min is not None or self.salary_max is not None
        ) and not self.currency:
            raise ValueError(
                'Currency is required when salary_min or salary_max is set.'
            )
        return self


class SessionUserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    fullname: str | None = None
    email: str | None = None


class SessionJdSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    role: str
    level: str
    skills: list[str]
    work_mode: str | None = None
    work_location: str | None = None
    employment_type: str | None = None
    status: str


class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    jd_id: UUID
    jd_role: str | None = None
    jd_level: str | None = None
    jd_skills: list[str] = Field(default_factory=list)
    hiring_manager_id: UUID
    hiring_manager_name: str | None = None
    assigned_hr_id: UUID | None = None
    assigned_hr_name: str | None = None
    department_id: UUID | None = None
    intake_code: str | None = None
    application_email: str | None = None
    headcount: int
    hired_count: int = 0
    pending_cv_count: int = 0
    total_cv_count: int = 0
    salary_min: Decimal | None = None
    salary_max: Decimal | None = None
    currency: str | None = None
    sla_due_at: datetime | None = None
    application_deadline: datetime | None = None
    status: str
    created_at: datetime
    updated_at: datetime


class SessionDetailResponse(SessionResponse):
    job_description: SessionJdSummary | None = None
    hiring_manager: SessionUserSummary | None = None
    assigned_hr: SessionUserSummary | None = None


class SessionCvItemResponse(BaseModel):
    cv_file_id: UUID | None = None
    processing_status: str | None = None
    id: str
    cv_id: UUID
    full_name: str
    email: str | None = None
    phone: str | None = None
    title: str
    total_months_of_experience: int | None = None
    experience_label: str
    skills: list[str] = Field(default_factory=list)
    education: str | None = None
    summary: str | None = None
    file_name: str | None = None
    status: Literal['PENDING', 'APPROVED', 'REJECTED']
    status_label: str
    screening_result: Literal['PENDING', 'PASSED', 'REJECTED'] = 'PENDING'
    screening_note: str | None = None
    screened_by: UUID | None = None
    screened_at: datetime | None = None
    imported_at: datetime | None = None
    interview_schedule: str | None = None
    cv_status: str | None = None


class SessionCvDecisionRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    action: Literal['approve', 'reject']
    reason: str = Field(default='', max_length=2000)
