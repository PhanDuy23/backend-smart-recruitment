from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from modules.cv.presentation.dtos.candidate import CandidateDTO
from modules.cv.presentation.dtos.cv_file import CvFileDTO
from modules.cv.presentation.dtos.cv_level import CvLevelDTO
from modules.cv.presentation.dtos.work_experience import WorkExperienceDTO
from shared.presentation.dtos import EntityResponseDTO, ResponseDTO


class SkillPreviewDTO(ResponseDTO):
    name: str
    skill_type: str
    years_of_experience: Decimal | None


class CvListCountsDTO(ResponseDTO):
    files: int
    work_experiences: int
    educations: int
    projects: int
    certificates: int
    skills: int
    languages: int


class CvListSummaryDTO(EntityResponseDTO):
    tenant_id: str
    title: str
    summary: str | None
    total_years_of_experience: Decimal | None
    expected_salary: Decimal | None
    currency: str | None
    available_from: datetime | None
    processing_status: str
    status: str

    candidate: CandidateDTO
    cv_level: CvLevelDTO | None
    primary_file: CvFileDTO | None
    current_work: WorkExperienceDTO | None
    skills_preview: list[SkillPreviewDTO]
    counts: CvListCountsDTO
