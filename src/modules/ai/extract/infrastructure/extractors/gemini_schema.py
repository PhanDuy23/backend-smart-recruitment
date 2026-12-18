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
from modules.ai.extract.domain.extracted_jd import TechnicalFocus
from modules.ai.extract.domain.cv_profile import CvLevelEnum

Name = Annotated[str, Field(min_length=1, max_length=255)]

# Per work/project entry; senior CVs can list long explicit tech stacks.
SKILLS_USED_LIST_MAX = 50

_LLM_ABSENT = frozenset({'null', 'none', 'n/a', 'na', 'nil', '-'})


def _is_llm_absent_string(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return True
    return stripped.casefold() in _LLM_ABSENT


def _coerce_llm_absent_value(value: Any) -> Any:
    """Map Gemini string sentinels (e.g. ``"null"``) to JSON null before validate."""
    if isinstance(value, str):
        return None if _is_llm_absent_string(value) else value
    if isinstance(value, dict):
        return {key: _coerce_llm_absent_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_coerce_llm_absent_value(item) for item in value]
    return value


def _normalize_url(value: Any) -> Any:
    """Supply HTTPS only for an explicitly provided, unambiguous bare domain."""
    if value is None:
        return None
    if not isinstance(value, str):
        return value
    text = value.strip()
    if _is_llm_absent_string(text):
        return None
    if '://' in text or any(char.isspace() for char in text):
        if not re.match(r'^https?://', text, re.I):
            return None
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
    if not re.match(r'^https?://', text, re.I):
        return None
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
    technical_focus: list[TechnicalFocus] = Field(default_factory=list, max_length=10)
    # Tên kỹ năng (raw) thực sự dùng trong mục này; Python chuẩn hóa canonical.
    skills_used: list[Name] = Field(
        default_factory=list, max_length=SKILLS_USED_LIST_MAX
    )


class EducationSchema(DatedSection):
    institution: Name | None = None
    degree: Name | None = None
    field_of_study: Name | None = None
    gpa: Amount | None = None
    # Chỉ điền khi CV ghi rõ scale ("3.38/4.0", "thang điểm 10");
    # null → Python fallback heuristic (≤4 → 4.0, ≤10 → 10.0, ≤100 → 100.0).
    gpa_scale: Amount | None = None
    description: str | None = None


class WorkSchema(DatedSection):
    company_name: Name | None = None
    position: Name | None = None
    employment_type: (
        Literal[
            'FULL_TIME',
            'PART_TIME',
            'CONTRACT',
            'INTERNSHIP',
            'FREELANCE',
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
    technical_focus: list[TechnicalFocus] = Field(default_factory=list, max_length=10)
    # Tên kỹ năng (raw) thực sự dùng trong mục này; Python chuẩn hóa canonical.
    skills_used: list[Name] = Field(
        default_factory=list, max_length=SKILLS_USED_LIST_MAX
    )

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
    months_of_experience: Months | None = None
    # LLM tự chuẩn hóa về snake_case lowercase (vd "React.js" → "react").
    # Python dùng làm fallback khi synonym dict không có key này.
    canonical: Annotated[str, Field(min_length=1, max_length=100)] | None = None


class LanguageSchema(Section):
    name: Annotated[str, Field(min_length=1, max_length=100)]
    code: Annotated[str, Field(max_length=20)] | None = None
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
    level: CvLevelEnum | None = None
    candidate: CandidateSchema
    skills: list[SkillSchema]
    languages: list[LanguageSchema]
    projects: list[ProjectSchema]
    educations: list[EducationSchema]
    work_experiences: list[WorkSchema]
    certificates: list[CertificateSchema]

    def to_profile(self) -> CVProfile:
        """Validate nested dataclasses and dates without accepting model-owned IDs."""
        from modules.ai.extract.domain.cv_profile import CVLanguage, CVSkill, Language, Skill  # noqa: PLC0415

        # skills: flat list[SkillSchema] → list[CVSkill]
        cv_skills: list[CVSkill] = []
        seen_skills: set[str] = set()
        for item in self.skills:
            key = item.name.casefold()
            if key in seen_skills:
                continue
            seen_skills.add(key)
            # llm_canonical: Gemini gợi ý canonical (snake_case lowercase).
            # Python enrichment dùng làm fallback khi synonym dict không có key.
            llm_canonical = (item.canonical or '').strip().lower() or None
            cv_skills.append(CVSkill(
                skill=Skill(name=item.name, llm_canonical=llm_canonical),
                months_of_experience=item.months_of_experience,
            ))

        # languages: flat list[LanguageSchema] → list[CVLanguage]
        cv_languages: list[CVLanguage] = []
        seen_langs: set[str] = set()
        for item in self.languages:
            key = item.name.casefold()
            if key in seen_langs:
                continue
            seen_langs.add(key)
            cv_languages.append(CVLanguage(
                language=Language(name=item.name, code=item.code),
                proficiency=item.proficiency,
                certificate=item.certificate,
            ))

        data = self.model_dump(exclude={'skills', 'languages'})
        profile = TypeAdapter(CVProfile).validate_python(data)
        profile.skills = cv_skills
        profile.languages = cv_languages
        return profile


# ── Lenient variants (validators preserved but not enforced) ─────────────────
# These subclasses disable cross-field date/state checks so that Gemini
# responses with hallucinated date ordering are accepted instead of rejected.
# The original validator methods remain on the parent classes and can be
# re-enabled by switching back to the strict classes.


class DatedSectionLenient(DatedSection):
    @model_validator(mode='after')
    def validate_dates(self) -> Self:  # type: ignore[override]
        return self


class ProjectSchemaLenient(DatedSectionLenient):
    name: Name | None = None
    description: str | None = None
    role: Name | None = None
    team_size: Annotated[int, Field(gt=0, strict=True)] | None = None
    responsibilities: str | None = None
    achievements: str | None = None
    project_url: URL | None = None
    github_url: URL | None = None
    domains: list[Name] = Field(default_factory=list, max_length=10)
    technical_focus: list[TechnicalFocus] = Field(default_factory=list, max_length=10)
    skills_used: list[Name] = Field(
        default_factory=list, max_length=SKILLS_USED_LIST_MAX
    )


class EducationSchemaLenient(DatedSectionLenient):
    institution: Name | None = None
    degree: Name | None = None
    field_of_study: Name | None = None
    gpa: Amount | None = None
    gpa_scale: Amount | None = None
    description: str | None = None


class WorkSchemaLenient(DatedSectionLenient):
    company_name: Name | None = None
    position: Name | None = None
    employment_type: (
        Literal[
            'FULL_TIME',
            'PART_TIME',
            'CONTRACT',
            'INTERNSHIP',
            'FREELANCE',
        ]
        | None
    ) = None
    location: Name | None = None
    is_current: Annotated[bool, Field(strict=True)] | None = None
    description: str | None = None
    responsibilities: str | None = None
    achievements: str | None = None
    domains: list[Name] = Field(default_factory=list, max_length=10)
    technical_focus: list[TechnicalFocus] = Field(default_factory=list, max_length=10)
    skills_used: list[Name] = Field(
        default_factory=list, max_length=SKILLS_USED_LIST_MAX
    )

    @model_validator(mode='after')
    def validate_current_work(self) -> Self:  # type: ignore[override]
        if self.is_current and self.end_date is not None:
            raise ValueError('Current employment must not have an end date.')
        return self


class CertificateSchemaLenient(CertificateSchema):
    @model_validator(mode='after')
    def validate_dates(self) -> Self:  # type: ignore[override]
        return self


class GeminiCVSchemaLenient(Section):
    """Same as GeminiCVSchema but cross-field date validators do not raise."""

    @model_validator(mode='before')
    @classmethod
    def coerce_llm_absent_sentinels(cls, data: Any) -> Any:
        return _coerce_llm_absent_value(data)

    gender_quote: str | None = None
    experience_quote: str | None = None
    title: Name | None = None
    summary: str | None = None
    total_months_of_experience: Months | None = None
    level: CvLevelEnum | None = None
    candidate: CandidateSchema
    skills: list[SkillSchema]
    languages: list[LanguageSchema]
    projects: list[ProjectSchemaLenient]
    educations: list[EducationSchemaLenient]
    work_experiences: list[WorkSchemaLenient]
    certificates: list[CertificateSchemaLenient]

    def to_profile(self) -> CVProfile:
        """Delegate to GeminiCVSchema.to_profile logic via model_dump round-trip."""
        from modules.ai.extract.domain.cv_profile import CVLanguage, CVSkill, Language, Skill  # noqa: PLC0415

        cv_skills: list[CVSkill] = []
        seen_skills: set[str] = set()
        for item in self.skills:
            key = item.name.casefold()
            if key in seen_skills:
                continue
            seen_skills.add(key)
            llm_canonical = (item.canonical or '').strip().lower() or None
            cv_skills.append(CVSkill(
                skill=Skill(name=item.name, llm_canonical=llm_canonical),
                months_of_experience=item.months_of_experience,
            ))

        cv_languages: list[CVLanguage] = []
        seen_langs: set[str] = set()
        for item in self.languages:
            key = item.name.casefold()
            if key in seen_langs:
                continue
            seen_langs.add(key)
            cv_languages.append(CVLanguage(
                language=Language(name=item.name, code=item.code),
                proficiency=item.proficiency,
                certificate=item.certificate,
            ))

        data = self.model_dump(exclude={'skills', 'languages', 'gender_quote', 'experience_quote'})
        profile = TypeAdapter(CVProfile).validate_python(data)
        profile.skills = cv_skills
        profile.languages = cv_languages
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
