"""CvDetailDTO — root aggregator.

Composes all per-entity DTOs into a single nested response object
representing the full state of a CV.
"""

from __future__ import annotations

from uuid import UUID

from pydantic import Field

from modules.cv.presentation.dtos.candidate import CandidateDTO
from modules.cv.presentation.dtos.certificate import CertificateDTO
from modules.cv.presentation.dtos.cv_file import CvFileDTO
from modules.cv.presentation.dtos.cv_level import CvLevelDTO
from modules.cv.presentation.dtos.education import EducationDTO
from modules.cv.presentation.dtos.jd_cv_match import JdCvMatchDTO
from modules.cv.presentation.dtos.language import LanguageDetailDTO
from modules.cv.presentation.dtos.project import ProjectDTO
from modules.cv.presentation.dtos.skill import SkillDetailDTO
from modules.cv.presentation.dtos.work_experience import WorkExperienceDTO
from shared.presentation.dtos import EntityResponseDTO, ResponseDTO


class ExperienceStatsDTO(ResponseDTO):
    total_formal_exp_months: int
    total_internship_months: int
    avg_tenure_months: float
    domains: list[str] = Field(default_factory=list)
    technical_focus: list[str] = Field(default_factory=list)


class ProvenSkillDTO(ResponseDTO):
    canonical: str
    total_months_used: int
    work_exp_count: int
    project_count: int


class RedFlagsDTO(ResponseDTO):
    job_hopping_detected: bool
    employment_gaps_months: int
    keyword_stuffing_ratio: float


class CvDetailDTO(EntityResponseDTO):
    """Full nested CV detail — all sections in one response object."""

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
    level: str | None = None  # LLM-extracted seniority: Intern|Junior|Middle|Senior|Lead|Principal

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
    jd_match: JdCvMatchDTO | None = None

    # ── cv_structured v2 aggregates (Python-computed) ─────────────────────────
    experience_stats: ExperienceStatsDTO | None = None
    proven_skills: list[ProvenSkillDTO] = Field(default_factory=list)
    red_flags: RedFlagsDTO | None = None

    # ── Scoring ───────────────────────────────────────────────────────────────
    # final_score: điểm tổng (None nếu chưa chấm)
    # score:       breakdown đầy đủ (component scores, weights, reasons, penalty)
    final_score: float | None = None
    score: dict | None = None
