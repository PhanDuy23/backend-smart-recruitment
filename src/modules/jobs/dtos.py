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
