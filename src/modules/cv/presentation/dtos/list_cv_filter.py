"""Request body DTOs for POST /cvs/filter."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from modules.cv.domain.enums import CvProcessingStatus, CvStatus, Gender
from shared.presentation.dtos import RequestDTO


class SortRequestDTO(RequestDTO):
    field: Literal[
        'created_at',
        'updated_at',
        'total_months_of_experience',
        'candidate_full_name',
    ] = 'created_at'
    order: Literal['asc', 'desc'] = 'desc'


class CvFilterRequestDTO(RequestDTO):
    title: str | None = None
    status: CvStatus | None = None
    processing_status: CvProcessingStatus | None = None
    cv_level_name: str | None = None
    min_total_months: int | None = None
    max_total_months: int | None = None
    created_from: float | None = None
    created_to: float | None = None
    updated_from: float | None = None
    updated_to: float | None = None


class CandidateFilterRequestDTO(RequestDTO):
    address: str | None = None
    gender: Gender | None = None


class SkillFilterItemRequestDTO(RequestDTO):
    name: str = Field(..., min_length=1)
    min_months: int | None = None


class SkillsFilterRequestDTO(RequestDTO):
    items: list[SkillFilterItemRequestDTO] = Field(default_factory=list)


class WorkExperienceFilterRequestDTO(RequestDTO):
    companies: list[str] = Field(default_factory=list)


class EducationFilterRequestDTO(RequestDTO):
    institutions: list[str] = Field(default_factory=list)


class ProjectFilterRequestDTO(RequestDTO):
    names: list[str] = Field(default_factory=list)


class CertificateFilterRequestDTO(RequestDTO):
    names: list[str] = Field(default_factory=list)


class LanguageFilterRequestDTO(RequestDTO):
    language: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)


class ListCvsFilterRequestDTO(RequestDTO):
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)
    expand: Literal['summary', 'full'] = 'summary'
    sort: SortRequestDTO = Field(default_factory=SortRequestDTO)
    search: str | None = None
    cv: CvFilterRequestDTO | None = None
    candidate: CandidateFilterRequestDTO | None = None
    skills: SkillsFilterRequestDTO | None = None
    work_experience: WorkExperienceFilterRequestDTO | None = None
    education: EducationFilterRequestDTO | None = None
    project: ProjectFilterRequestDTO | None = None
    certificate: CertificateFilterRequestDTO | None = None
    language: LanguageFilterRequestDTO | None = None

    @field_validator('search')
    @classmethod
    def normalize_search(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None
