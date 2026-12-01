"""CV content schema, separate from database IDs and upload metadata."""

import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal, Self
from urllib.parse import urlsplit

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    TypeAdapter,
    model_validator,
)

from modules.ai.extract.domain.cv_profile import CVProfile

Name = Annotated[str, Field(min_length=1, max_length=255)]


def _normalize_url(value: Any) -> Any:
    """Supply HTTPS only for an explicitly provided, unambiguous bare domain."""
    if not isinstance(value, str):
        return value
    text = value.strip()
    if '://' in text or any(char.isspace() for char in text):
        return text
    try:
        parts = urlsplit('https://' + text)
        hostname = parts.hostname or ''
        domain = re.fullmatch(
            r'(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}',
            hostname,
        )
        if domain and parts.username is None and parts.password is None:
            _ = parts.port
            return 'https://' + text
    except ValueError:
        pass
    return text


URL = Annotated[
    str, BeforeValidator(_normalize_url), Field(max_length=500, pattern=r'^https?://')
]
Amount = Annotated[Decimal, Field(ge=0)]
Months = Annotated[int, Field(ge=0, le=2147483647, strict=True)]


class Section(BaseModel):
    model_config = ConfigDict(
        extra='forbid',
        str_strip_whitespace=True,
        allow_inf_nan=False,
    )


class CandidateSchema(Section):
    full_name: Name | None = None
    email: Annotated[str, Field(max_length=255)] | None = None
    phone_number: Annotated[str, Field(max_length=50)] | None = None
    address: str | None = None
    date_of_birth: date | None = None
    gender: Literal['male', 'female', 'other'] | None = None
    linked_in_url: URL | None = None
    github_url: URL | None = None
    portfolio_url: URL | None = None


class DatedSection(Section):
    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode='after')
    def validate_dates(self) -> Self:
        if self.start_date and self.end_date and self.start_date > self.end_date:
            message = 'Start date must not be after end date.'
            raise ValueError(message)
        return self


class ProjectSchema(DatedSection):
    name: Name | None = None
    description: str | None = None
    role: Name | None = None
    team_size: Annotated[int, Field(gt=0, strict=True)] | None = None
    responsibilities: str | None = None
    achievements: str | None = None
    project_url: URL | None = None
    github_url: URL | None = None
    # ── cv_structured v2 — LLM phân loại ngữ cảnh ───────────────────────────
    domains: list[Name] = Field(default_factory=list, max_length=10)
    technical_focus: list[Name] = Field(default_factory=list, max_length=10)


class EducationSchema(DatedSection):
    institution: Name | None = None
    degree: Name | None = None
    field_of_study: Name | None = None
    gpa: Amount | None = None
    description: str | None = None


class WorkSchema(DatedSection):
    company_name: Name | None = None
    position: Name | None = None
    employment_type: (
        Literal[
            'full_time',
            'part_time',
            'contract',
            'internship',
            'freelance',
        ]
        | None
    ) = None
    location: Name | None = None
    is_current: Annotated[bool, Field(strict=True)] | None = None
    description: str | None = None
    responsibilities: str | None = None
    achievements: str | None = None
    # ── cv_structured v2 — LLM phân loại ngữ cảnh ───────────────────────────
    domains: list[Name] = Field(default_factory=list, max_length=10)
    technical_focus: list[Name] = Field(default_factory=list, max_length=10)

    @model_validator(mode='after')
    def validate_current_work(self) -> Self:
        if self.is_current and self.end_date:
            message = 'Current employment must not have an end date.'
            raise ValueError(message)
        return self


class CertificateSchema(Section):
    name: Name | None = None
    issuing_organization: Name | None = None
    issue_date: date | None = None
    expiration_date: date | None = None
    credential_id: Name | None = None
    credential_url: URL | None = None
    description: str | None = None

    @model_validator(mode='after')
    def validate_dates(self) -> Self:
        if (
            self.issue_date
            and self.expiration_date
            and self.issue_date > self.expiration_date
        ):
            message = 'Certificate expiration must not precede its issue date.'
            raise ValueError(message)
        return self


class SkillSchema(Section):
    name: Annotated[str, Field(min_length=1, max_length=100)]
    skill_type: Literal[1, 2] | None = None
    description: str | None = None


class CVSkillSchema(Section):
    skill: SkillSchema
    months_of_experience: Months | None = None


class LanguageSchema(Section):
    name: Annotated[str, Field(min_length=1, max_length=100)]
    code: Annotated[str, Field(max_length=20)] | None = None


class CVLanguageSchema(Section):
    language: LanguageSchema
    proficiency: (
        Literal[
            'beginner',
            'elementary',
            'intermediate',
            'advanced',
            'fluent',
            'native',
        ]
        | None
    ) = None
    certificate: Name | None = None


class GeminiCVSchema(Section):
    title: Name | None = None
    summary: str | None = None
    total_months_of_experience: Months | None = None
    expected_salary: Amount | None = None
    currency: Annotated[str, Field(max_length=10)] | None = None
    available_from: date | None = None
    candidate: CandidateSchema
    skills: list[CVSkillSchema]
    languages: list[CVLanguageSchema]
    projects: list[ProjectSchema]
    educations: list[EducationSchema]
    work_experiences: list[WorkSchema]
    certificates: list[CertificateSchema]

    def to_profile(self) -> CVProfile:
        """Validate nested dataclasses and dates without accepting model-owned IDs."""
        profile = TypeAdapter(CVProfile).validate_python(self.model_dump())
        # Lookup names are shared globally; repeated mentions must not
        # produce duplicate join rows. Preserve the first entry's details.
        skills = {}
        for item in profile.skills:
            skills.setdefault(item.skill.name.casefold(), item)
        profile.skills = list(skills.values())
        languages = {}
        for item in profile.languages:
            languages.setdefault(item.language.name.casefold(), item)
        profile.languages = list(languages.values())
        return profile


def response_schema() -> dict[str, Any]:
    """Keep supported JSON Schema keys; validation remains stricter locally."""
    supported = {
        '$defs',
        '$ref',
        'type',
        'format',
        'description',
        'enum',
        'items',
        'minimum',
        'maximum',
        'anyOf',
        'properties',
        'additionalProperties',
        'required',
        'minItems',
        'maxItems',
    }

    def clean(value: Any) -> Any:
        if isinstance(value, list):
            return [clean(item) for item in value]
        if not isinstance(value, dict):
            return value
        if 'anyOf' in value and any(v.get('type') == 'number' for v in value['anyOf']):
            value = dict(value)
            value['anyOf'] = [v for v in value['anyOf'] if v.get('type') != 'string']
        result = {}
        for key, item in value.items():
            if key not in supported:
                continue
            if key in {'properties', '$defs'}:
                result[key] = {name: clean(schema) for name, schema in item.items()}
            else:
                result[key] = clean(item)
        return result

    return clean(GeminiCVSchema.model_json_schema())
