"""Cấu trúc một CV theo schema DB; đây là dữ liệu Python, chưa phải ORM."""

# Preserve the existing Phase 1 output field names.
# ruff: noqa: N815

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

# candidate         → thông tin ứng viên
# cvLevel           → cấp độ CV
# skills            → danh sách kỹ năng
# projects          → danh sách dự án
# education         → danh sách học vấn
# workExperience    → danh sách kinh nghiệm làm việc
# certificates      → danh sách chứng chỉ
# languages         → danh sách ngoại ngữ
# processingHistory → lịch sử xử lý CV


@dataclass
class Candidate:
    candidateId: UUID | None = None
    tenantId: UUID | None = None
    fullName: str | None = None
    email: str | None = None
    phoneNumber: str | None = None
    address: str | None = None
    dateOfBirth: date | None = None
    gender: str | None = None
    linkedInUrl: str | None = None
    githubUrl: str | None = None
    portfolioUrl: str | None = None
    createdAt: datetime | None = None
    updatedAt: datetime | None = None
    createdBy: UUID | None = None
    updatedBy: UUID | None = None


@dataclass
class CVLevel:
    cvLevelId: UUID | None = None
    name: str | None = None
    description: str | None = None
    createdAt: datetime | None = None
    updatedAt: datetime | None = None


@dataclass
class Skill:
    skillId: UUID | None = None
    skillType: int | None = None
    name: str | None = None
    description: str | None = None
    createdAt: datetime | None = None
    updatedAt: datetime | None = None


@dataclass
class CVSkill:
    cvSkillId: UUID | None = None
    cvId: UUID | None = None
    skillId: UUID | None = None
    yearsOfExperience: Decimal | None = None
    createdAt: datetime | None = None
    updatedAt: datetime | None = None
    createdBy: UUID | None = None
    updatedBy: UUID | None = None
    skill: Skill | None = None


@dataclass
class Project:
    projectId: UUID | None = None
    cvId: UUID | None = None
    name: str | None = None
    description: str | None = None
    role: str | None = None
    startDate: date | None = None
    endDate: date | None = None
    teamSize: int | None = None
    responsibilities: str | None = None
    achievements: str | None = None
    projectUrl: str | None = None
    githubUrl: str | None = None
    createdAt: datetime | None = None
    updatedAt: datetime | None = None
    createdBy: UUID | None = None
    updatedBy: UUID | None = None


@dataclass
class Education:
    educationId: UUID | None = None
    cvId: UUID | None = None
    institution: str | None = None
    degree: str | None = None
    fieldOfStudy: str | None = None
    startDate: date | None = None
    endDate: date | None = None
    gpa: Decimal | None = None
    description: str | None = None
    createdAt: datetime | None = None
    updatedAt: datetime | None = None
    createdBy: UUID | None = None
    updatedBy: UUID | None = None


@dataclass
class WorkExperience:
    workExperienceId: UUID | None = None
    cvId: UUID | None = None
    companyName: str | None = None
    position: str | None = None
    employmentType: str | None = None
    location: str | None = None
    startDate: date | None = None
    endDate: date | None = None
    isCurrent: bool | None = None
    description: str | None = None
    responsibilities: str | None = None
    achievements: str | None = None
    createdAt: datetime | None = None
    updatedAt: datetime | None = None
    createdBy: UUID | None = None
    updatedBy: UUID | None = None


@dataclass
class Certificate:
    certificateId: UUID | None = None
    cvId: UUID | None = None
    name: str | None = None
    issuingOrganization: str | None = None
    issueDate: date | None = None
    expirationDate: date | None = None
    credentialId: str | None = None
    credentialUrl: str | None = None
    description: str | None = None
    createdAt: datetime | None = None
    updatedAt: datetime | None = None
    createdBy: UUID | None = None
    updatedBy: UUID | None = None


@dataclass
class Language:
    languageId: UUID | None = None
    name: str | None = None
    code: str | None = None


@dataclass
class CVLanguage:
    cvLanguageId: UUID | None = None
    cvId: UUID | None = None
    languageId: UUID | None = None
    proficiency: str | None = None
    certificate: str | None = None
    createdAt: datetime | None = None
    updatedAt: datetime | None = None
    createdBy: UUID | None = None
    updatedBy: UUID | None = None
    language: Language | None = None


@dataclass
class CVProcessing:
    cvProcessingId: UUID | None = None
    cvId: UUID | None = None
    processingType: str | None = None
    status: str | None = None
    model: str | None = None
    prompt: str | None = None
    resultJson: dict[str, Any] | None = None
    errorMessage: str | None = None
    startedAt: datetime | None = None
    completedAt: datetime | None = None
    createdAt: datetime | None = None
    updatedAt: datetime | None = None
    createdBy: UUID | None = None
    updatedBy: UUID | None = None


@dataclass
class CVProfile:
    """Bản ghi CV và các bản ghi liên quan; None nghĩa là chưa có dữ liệu."""

    cvId: UUID | None = None
    tenantId: UUID | None = None
    candidateId: UUID | None = None
    cvLevelId: UUID | None = None
    title: str | None = None
    summary: str | None = None
    totalYearsOfExperience: Decimal | None = None
    expectedSalary: Decimal | None = None
    currency: str | None = None
    availableFrom: date | None = None
    fileName: str | None = None
    filePath: str | None = None
    fileType: str | None = None
    fileSize: int | None = None
    extractedText: str | None = None
    processingStatus: str | None = None
    status: str | None = None
    createdAt: datetime | None = None
    updatedAt: datetime | None = None
    createdBy: UUID | None = None
    updatedBy: UUID | None = None

    candidate: Candidate = field(default_factory=Candidate)
    cvLevel: CVLevel | None = None
    skills: list[CVSkill] = field(default_factory=list)
    projects: list[Project] = field(default_factory=list)
    education: list[Education] = field(default_factory=list)
    workExperience: list[WorkExperience] = field(default_factory=list)
    certificates: list[Certificate] = field(default_factory=list)
    languages: list[CVLanguage] = field(default_factory=list)
    processingHistory: list[CVProcessing] = field(default_factory=list)
