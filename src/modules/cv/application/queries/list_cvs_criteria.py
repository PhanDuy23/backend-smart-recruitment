"""Filter criteria for listing CVs (application layer, framework-agnostic)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from uuid import UUID


class CvListExpand(StrEnum):
    BASIC = 'basic'
    SUMMARY = 'summary'
    FULL = 'full'


class CvListSortField(StrEnum):
    CREATED_AT = 'created_at'
    UPDATED_AT = 'updated_at'
    TOTAL_MONTHS_OF_EXPERIENCE = 'total_months_of_experience'
    CANDIDATE_FULL_NAME = 'candidate_full_name'
    JD_CV_SIMILARITY = 'jd_cv_similarity'
    FINAL_SCORE = 'final_score'


class SortOrder(StrEnum):
    ASC = 'asc'
    DESC = 'desc'


class JdCvMatchAggregate(StrEnum):
    """How to combine per-field cosine similarities (see docs/cv/filter-api.md)."""

    MEAN = 'mean'
    SUM = 'sum'


@dataclass(frozen=True)
class CvListSortCriteria:
    field: CvListSortField = CvListSortField.CREATED_AT
    order: SortOrder = SortOrder.DESC


@dataclass(frozen=True)
class CvFilterCriteria:
    ids: tuple[UUID, ...] | None = None
    title: str | None = None
    status: str | None = None
    statuses: tuple[str, ...] | None = None
    processing_status: str | None = None
    cv_level_name: str | None = None
    min_total_months: int | None = None
    max_total_months: int | None = None
    created_from: float | None = None
    created_to: float | None = None
    updated_from: float | None = None
    updated_to: float | None = None


@dataclass(frozen=True)
class CandidateFilterCriteria:
    address: str | None = None
    gender: str | None = None


@dataclass(frozen=True)
class SkillFilterItemCriteria:
    name: str
    min_months: int | None = None


@dataclass(frozen=True)
class SkillsFilterCriteria:
    items: tuple[SkillFilterItemCriteria, ...] = ()


@dataclass(frozen=True)
class WorkExperienceFilterCriteria:
    companies: tuple[str, ...] = ()


@dataclass(frozen=True)
class EducationFilterCriteria:
    institutions: tuple[str, ...] = ()


@dataclass(frozen=True)
class ProjectFilterCriteria:
    names: tuple[str, ...] = ()


@dataclass(frozen=True)
class CertificateFilterCriteria:
    names: tuple[str, ...] = ()


@dataclass(frozen=True)
class LanguageFilterCriteria:
    languages: tuple[str, ...] = ()


@dataclass(frozen=True)
class ListCvsCriteria:
    """Phiên tuyển dụng (tùy chọn khi liệt kê; khi sort theo JD–CV, repository resolve `jd_id` từ session)."""
    recruitment_session_id: UUID | None = None
    assigned_hr_id: UUID | None = None
    page: int = 1
    page_size: int = 20
    expand: CvListExpand = CvListExpand.SUMMARY
    sort: CvListSortCriteria = field(default_factory=CvListSortCriteria)
    """Combine similarities: mean (default) or sum of cosine similarities."""
    jd_cv_match_aggregate: JdCvMatchAggregate = JdCvMatchAggregate.MEAN
    search: str | None = None
    cv: CvFilterCriteria | None = None
    candidate: CandidateFilterCriteria | None = None
    skills: SkillsFilterCriteria | None = None
    work_experience: WorkExperienceFilterCriteria | None = None
    education: EducationFilterCriteria | None = None
    project: ProjectFilterCriteria | None = None
    certificate: CertificateFilterCriteria | None = None
    language: LanguageFilterCriteria | None = None

    @property
    def skip(self) -> int:
        return (self.page - 1) * self.page_size
