from __future__ import annotations

from uuid import UUID

from modules.cv.presentation.dtos.candidate import CandidateDTO
from modules.cv.presentation.dtos.cv_file import CvFileDTO
from modules.cv.presentation.dtos.cv_level import CvLevelDTO
from modules.cv.presentation.dtos.jd_cv_match import JdCvMatchDTO
from modules.cv.presentation.dtos.work_experience import WorkExperienceDTO
from shared.presentation.dtos import EntityResponseDTO, ResponseDTO


class SkillPreviewDTO(ResponseDTO):
    name: str
    skill_type: str
    months_of_experience: int | None


class CvListCountsDTO(ResponseDTO):
    files: int
    work_experiences: int
    educations: int
    projects: int
    certificates: int
    skills: int
    languages: int


class CvListSummaryDTO(EntityResponseDTO):
    recruitment_session_id: UUID
    title: str
    summary: str | None
    note: str | None = None
    interview_schedule: str | None = None
    interview_mode: str | None = None
    interview_location: str | None = None
    total_months_of_experience: int | None
    processing_status: str
    error_reason: str | None = None
    status: str
    level: str | None = None

    # Điểm tổng từ scoring pipeline (None nếu chưa chấm)
    final_score: float | None = None

    candidate: CandidateDTO
    cv_level: CvLevelDTO | None
    primary_file: CvFileDTO | None
    current_work: WorkExperienceDTO | None
    skills_preview: list[SkillPreviewDTO]
    counts: CvListCountsDTO
    jd_match: JdCvMatchDTO | None = None
