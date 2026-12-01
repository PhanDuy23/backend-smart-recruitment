"""Request DTOs for PATCH candidate / CV profile (partial updates)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import ConfigDict, EmailStr, Field, field_validator, model_validator

from modules.cv.domain.enums import Gender, Proficiency
from shared.presentation.dtos import RequestDTO


class PartialUpdateCandidateNestedDTO(RequestDTO):
    """Nested candidate patch inside PATCH /cvs/{id} (no standalone empty-body rule)."""

    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    email: EmailStr | None = None
    phone_number: str | None = Field(default=None, max_length=50)
    address: str | None = Field(default=None, max_length=2000)
    date_of_birth: datetime | None = None
    gender: Gender | None = None
    linked_in_url: str | None = Field(default=None, max_length=500)
    github_url: str | None = Field(default=None, max_length=500)
    portfolio_url: str | None = Field(default=None, max_length=500)

    @field_validator('email', mode='before')
    @classmethod
    def normalize_email(cls, value):
        if value is None:
            return value
        if isinstance(value, str):
            return value.strip().lower() or None
        return value

    @field_validator('full_name', mode='before')
    @classmethod
    def full_name_not_null(cls, value):
        if value is None:
            raise ValueError('full_name cannot be null.')
        return value


class PartialUpdateCandidateRequestDTO(PartialUpdateCandidateNestedDTO):
    @model_validator(mode='after')
    def at_least_one_field(self):
        if not self.model_fields_set:
            raise ValueError('Provide at least one field to update.')
        return self


class WorkExperiencePatchDTO(RequestDTO):
    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    id: str | None = None
    company_name: str | None = None
    position: str | None = None
    employment_type: str | None = None
    location: str | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    is_current: bool = False
    description: str | None = None
    responsibilities: str | None = None
    achievements: str | None = None


class EducationPatchDTO(RequestDTO):
    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    id: str | None = None
    institution: str | None = None
    degree: str | None = None
    field_of_study: str | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    gpa: Decimal | None = None
    description: str | None = None


class ProjectPatchDTO(RequestDTO):
    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    id: str | None = None
    name: str | None = None
    description: str | None = None
    role: str | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    team_size: int | None = Field(default=None, ge=0)
    responsibilities: str | None = None
    achievements: str | None = None
    project_url: str | None = None
    github_url: str | None = None


class CertificatePatchDTO(RequestDTO):
    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    id: str | None = None
    name: str | None = None
    issuing_organization: str | None = None
    issue_date: datetime | None = None
    expiration_date: datetime | None = None
    credential_id: str | None = None
    credential_url: str | None = None
    description: str | None = None


class SkillPatchDTO(RequestDTO):
    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    cv_skill_id: str | None = None
    skill_id: str | None = None
    skill_type: Literal['TECHNICAL', 'SOFT']
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    months_of_experience: int | None = Field(default=None, ge=0)

    @field_validator('skill_type', mode='before')
    @classmethod
    def normalize_skill_type(cls, value):
        if isinstance(value, str):
            return value.strip().upper()
        return value


class LanguagePatchDTO(RequestDTO):
    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    cv_language_id: str | None = None
    language_id: str | None = None
    name: str = Field(..., min_length=1, max_length=255)
    code: str | None = Field(default=None, max_length=16)
    proficiency: Proficiency | None = None
    certificate: str | None = Field(default=None, max_length=500)


class PartialUpdateCvRequestDTO(RequestDTO):
    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=255)
    summary: str | None = Field(default=None, max_length=50_000)
    note: str | None = Field(default=None, max_length=200_000)
    interview_schedule: str | None = Field(default=None, max_length=2000)
    total_months_of_experience: int | None = Field(default=None, ge=0)
    expected_salary: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=10)
    available_from: datetime | None = None
    cv_level_id: UUID | None = None

    candidate: PartialUpdateCandidateNestedDTO | None = None
    work_experiences: list[WorkExperiencePatchDTO] | None = None
    educations: list[EducationPatchDTO] | None = None
    projects: list[ProjectPatchDTO] | None = None
    certificates: list[CertificatePatchDTO] | None = None
    skills: list[SkillPatchDTO] | None = None
    languages: list[LanguagePatchDTO] | None = None

    @field_validator('title', mode='before')
    @classmethod
    def title_not_null(cls, value):
        if value is None:
            raise ValueError('title cannot be null.')
        return value

    @model_validator(mode='after')
    def at_least_one_field(self):
        if not self.model_fields_set:
            raise ValueError('Provide at least one field to update.')
        if (
            'candidate' in self.model_fields_set
            and self.candidate is not None
            and not self.candidate.model_fields_set
        ):
            raise ValueError('candidate must include at least one field.')
        return self
