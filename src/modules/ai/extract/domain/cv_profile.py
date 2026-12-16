"""Cấu trúc một CV theo schema DB; đây là dữ liệu Python, chưa phải ORM."""

# Field names follow the CV module snake_case convention.

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

# candidate         → thông tin ứng viên
# cv_level           → cấp độ CV
# skills            → danh sách kỹ năng
# projects          → danh sách dự án
# educations         → danh sách học vấn
# work_experiences    → danh sách kinh nghiệm làm việc
# certificates      → danh sách chứng chỉ
# languages         → danh sách ngoại ngữ
# processing_history → lịch sử xử lý CV

# Giá trị hợp lệ cho trường level — dùng chung cho GeminiCVSchema và CVProfile.
CvLevelEnum = Literal['Intern', 'Junior', 'Middle', 'Senior', 'Lead', 'Principal']


@dataclass
class Candidate:
    id: UUID | None = None

    full_name: str | None = None
    email: str | None = None
    phone_number: str | None = None
    address: str | None = None
    date_of_birth: date | None = None
    gender: str | None = None
    linked_in_url: str | None = None
    github_url: str | None = None
    portfolio_url: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    created_by: UUID | None = None
    updated_by: UUID | None = None


@dataclass
class CVLevel:
    id: UUID | None = None
    name: str | None = None
    description: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


@dataclass
class Skill:
    id: UUID | None = None
    skill_type: str | None = None
    name: str | None = None
    description: str | None = None
    # ── cv_structured v2 (Python-computed) ───────────────────────────────────
    canonical: str | None = None
    # LLM gợi ý canonical (snake_case lowercase); Python enrichment dùng làm
    # fallback khi synonym dict không có key. Không lưu DB — chỉ dùng in-process.
    llm_canonical: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


@dataclass
class CVSkill:
    id: UUID | None = None
    cv_id: UUID | None = None
    skill_id: UUID | None = None
    months_of_experience: int | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    created_by: UUID | None = None
    updated_by: UUID | None = None
    skill: Skill | None = None


@dataclass
class Project:
    id: UUID | None = None
    cv_id: UUID | None = None
    name: str | None = None
    description: str | None = None
    role: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    team_size: int | None = None
    responsibilities: str | None = None
    achievements: str | None = None
    project_url: str | None = None
    github_url: str | None = None
    # ── cv_structured v2 (Python-computed) ───────────────────────────────────
    duration_months: int | None = None
    has_public_repo: bool = False
    skills_canonical: list[str] = field(default_factory=list)
    # Tên kỹ năng raw do LLM nhận diện trong project này (chưa chuẩn hóa).
    skills_used: list[str] = field(default_factory=list)
    domains: list[str] = field(default_factory=list)
    technical_focus: list[str] = field(default_factory=list)
    depth_evaluation: dict | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    created_by: UUID | None = None
    updated_by: UUID | None = None


@dataclass
class Education:
    id: UUID | None = None
    cv_id: UUID | None = None
    institution: str | None = None
    degree: str | None = None
    field_of_study: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    gpa: Decimal | None = None
    description: str | None = None
    # ── cv_structured v2 (Python-computed) ───────────────────────────────────
    is_tech_major: bool = False
    gpa_scale: float | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    created_by: UUID | None = None
    updated_by: UUID | None = None


@dataclass
class WorkExperience:
    id: UUID | None = None
    cv_id: UUID | None = None
    company_name: str | None = None
    position: str | None = None
    employment_type: str | None = None
    location: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    is_current: bool | None = None
    description: str | None = None
    responsibilities: str | None = None
    achievements: str | None = None
    # ── cv_structured v2 (Python-computed / LLM-enriched) ────────────────────
    duration_months: int | None = None
    skills_canonical: list[str] = field(default_factory=list)
    # Tên kỹ năng raw do LLM nhận diện trong mục này (chưa chuẩn hóa).
    skills_used: list[str] = field(default_factory=list)
    domains: list[str] = field(default_factory=list)
    technical_focus: list[str] = field(default_factory=list)
    depth_evaluation: dict | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    created_by: UUID | None = None
    updated_by: UUID | None = None


@dataclass
class Certificate:
    id: UUID | None = None
    cv_id: UUID | None = None
    name: str | None = None
    issuing_organization: str | None = None
    issue_date: date | None = None
    expiration_date: date | None = None
    credential_id: str | None = None
    credential_url: str | None = None
    description: str | None = None
    # ── cv_structured v2 (Python-computed) ───────────────────────────────────
    credibility_tier: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    created_by: UUID | None = None
    updated_by: UUID | None = None


@dataclass
class Language:
    id: UUID | None = None
    name: str | None = None
    code: str | None = None


@dataclass
class CVLanguage:
    id: UUID | None = None
    cv_id: UUID | None = None
    language_id: UUID | None = None
    proficiency: str | None = None
    certificate: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    created_by: UUID | None = None
    updated_by: UUID | None = None
    language: Language | None = None


@dataclass
class CVProcessing:
    id: UUID | None = None
    cv_id: UUID | None = None
    processing_type: str | None = None
    status: str | None = None
    model: str | None = None
    prompt: str | None = None
    result_json: dict[str, Any] | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    created_by: UUID | None = None
    updated_by: UUID | None = None


@dataclass
class CVProfile:
    """Bản ghi CV và các bản ghi liên quan; None nghĩa là chưa có dữ liệu."""

    id: UUID | None = None

    candidate_id: UUID | None = None
    cv_level_id: UUID | None = None
    level: CvLevelEnum | None = None  # LLM-extracted seniority level
    title: str | None = None
    summary: str | None = None
    total_months_of_experience: int | None = None
    file_name: str | None = None
    file_path: str | None = None
    file_type: str | None = None
    file_size: int | None = None
    extracted_text: str | None = None
    processing_status: str | None = None
    status: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    created_by: UUID | None = None
    updated_by: UUID | None = None

    candidate: Candidate = field(default_factory=Candidate)
    cv_level: CVLevel | None = None
    skills: list[CVSkill] = field(default_factory=list)
    projects: list[Project] = field(default_factory=list)
    educations: list[Education] = field(default_factory=list)
    work_experiences: list[WorkExperience] = field(default_factory=list)
    certificates: list[Certificate] = field(default_factory=list)
    languages: list[CVLanguage] = field(default_factory=list)
    processing_history: list[CVProcessing] = field(default_factory=list)
    # Pipeline-only: Gemini usage rows merged into cv_files.extraction_report.
    extraction_llm_calls: list[dict[str, Any]] = field(default_factory=list)
