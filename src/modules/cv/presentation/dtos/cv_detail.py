"""CvDetailDTO — root aggregator.

Composes all per-entity DTOs into a single nested response object
representing the full state of a CV.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from modules.cv.presentation.dtos.candidate import CandidateDTO
from modules.cv.presentation.dtos.certificate import CertificateDTO
from modules.cv.presentation.dtos.cv_level import CvLevelDTO
from modules.cv.presentation.dtos.education import EducationDTO
from modules.cv.presentation.dtos.language import LanguageDetailDTO
from modules.cv.presentation.dtos.project import ProjectDTO
from modules.cv.presentation.dtos.skill import SkillDetailDTO
from modules.cv.presentation.dtos.cv_file import CvFileDTO
from modules.cv.presentation.dtos.work_experience import WorkExperienceDTO
from shared.presentation.dtos import EntityResponseDTO


class CvDetailDTO(EntityResponseDTO):
    """Full nested CV detail — all sections in one response object."""

    tenant_id: str
    title: str
    summary: str | None
    total_years_of_experience: Decimal | None
    expected_salary: Decimal | None
    currency: str | None
    available_from: datetime | None
    processing_status: str
    status: str

    # ── Nested objects ─────────────────────────────────────────────────────────
    candidate: CandidateDTO
    cv_level: CvLevelDTO | None

    # ── Lists ──────────────────────────────────────────────────────────────────
    files: list[CvFileDTO]
    work_experiences: list[WorkExperienceDTO]
    educations: list[EducationDTO]
    projects: list[ProjectDTO]
    certificates: list[CertificateDTO]
    skills: list[SkillDetailDTO]
    languages: list[LanguageDetailDTO]
