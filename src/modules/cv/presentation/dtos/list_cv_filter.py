"""Request body DTOs for POST /api/v1/cvs/filter (requires session viewer: HR, HR Manager, Hiring Manager)."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from modules.cv.domain.enums import CvProcessingStatus, CvStatus, Gender
from shared.presentation.dtos import RequestDTO


class SortRequestDTO(RequestDTO):
    field: Literal[
        'created_at',
        'updated_at',
        'total_months_of_experience',
        'candidate_full_name',
        'jd_cv_similarity',
        'final_score',
    ] = 'created_at'
    order: Literal['asc', 'desc'] = 'desc'


class CvFilterRequestDTO(RequestDTO):
    ids: list[UUID] | None = None
    title: str | None = None
    status: CvStatus | None = None
    statuses: list[CvStatus] | None = None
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
    """Phiên tuyển dụng (tùy chọn khi xem tổng hợp; bắt buộc khi `sort.field` = `jd_cv_similarity`)."""
    recruitment_session_id: UUID | None = None
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)
    expand: Literal['basic', 'summary', 'full'] = 'summary'
    sort: SortRequestDTO = Field(default_factory=SortRequestDTO)
    """Cách gộp độ tương đồng cosine giữa các cặp vector JD↔CV: `mean` (mặc định) hoặc `sum`."""
    jd_cv_match_aggregate: Literal['mean', 'sum'] = 'mean'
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

