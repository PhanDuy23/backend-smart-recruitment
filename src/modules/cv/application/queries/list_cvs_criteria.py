"""Filter criteria for listing CVs (application layer, framework-agnostic)."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum


class CvListExpand(StrEnum):
    SUMMARY = 'summary'
    FULL = 'full'


class CvListSortField(StrEnum):
    CREATED_AT = 'created_at'
    UPDATED_AT = 'updated_at'
    TOTAL_YEARS_OF_EXPERIENCE = 'total_years_of_experience'
    CANDIDATE_FULL_NAME = 'candidate_full_name'


class SortOrder(StrEnum):
    ASC = 'asc'
    DESC = 'desc'


@dataclass(frozen=True)
class CvListSortCriteria:
    field: CvListSortField = CvListSortField.CREATED_AT
    order: SortOrder = SortOrder.DESC


@dataclass(frozen=True)
class CvFilterCriteria:
    title: str | None = None
    status: str | None = None
    processing_status: str | None = None
    cv_level_name: str | None = None
    min_total_years: Decimal | None = None
    max_total_years: Decimal | None = None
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
    min_years: Decimal | None = None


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
    page: int = 1
    page_size: int = 20
    expand: CvListExpand = CvListExpand.SUMMARY
    sort: CvListSortCriteria = field(default_factory=CvListSortCriteria)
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
