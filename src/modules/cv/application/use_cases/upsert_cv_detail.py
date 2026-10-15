"""UpsertCvDetail use case.

Receives a CvDetailDTO (the full CV snapshot from AI extraction or user edit)
and synchronises every section to the database:

  Candidate    — update fields from dto.candidate
  Cv           — update fields from dto (title, summary, status, etc.)
  WorkExperience, Education, Project, Certificate
               — upsert by id: create if new, update if existing, delete removed
  Skills       — get_or_create Skill, then upsert CvSkill by (cv_id, skill_id)
  Languages    — get_or_create Language, then upsert CvLanguage by (cv_id, language_id)
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from simple_result import Err, Ok, Result

from modules.cv.domain.entities.candidate import Candidate
from modules.cv.domain.entities.certificate import Certificate
from modules.cv.domain.entities.cv import Cv
from modules.cv.domain.entities.cv_language import CvLanguage
from modules.cv.domain.entities.cv_skill import CvSkill
from modules.cv.domain.entities.education import Education
from modules.cv.domain.entities.project import Project
from modules.cv.domain.entities.work_experience import WorkExperience
from modules.cv.domain.enums import (
    CvProcessingStatus,
    CvStatus,
    EmploymentType,
    Gender,
    Proficiency,
    SkillType,
)
from modules.cv.domain.interfaces.candidate_repository import CandidateRepositoryABC
from modules.cv.domain.interfaces.certificate_repository import CertificateRepositoryABC
from modules.cv.domain.interfaces.cv_language_repository import CvLanguageRepositoryABC
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.cv.domain.interfaces.cv_skill_repository import CvSkillRepositoryABC
from modules.cv.domain.interfaces.education_repository import EducationRepositoryABC
from modules.cv.domain.interfaces.language_repository import LanguageRepositoryABC
from modules.cv.domain.interfaces.project_repository import ProjectRepositoryABC
from modules.cv.domain.interfaces.skill_repository import SkillRepositoryABC
from modules.cv.domain.interfaces.work_experience_repository import (
    WorkExperienceRepositoryABC,
)
from modules.cv.presentation.dtos.certificate import CertificateDTO
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO
from modules.cv.presentation.dtos.education import EducationDTO
from modules.cv.presentation.dtos.project import ProjectDTO
from modules.cv.presentation.dtos.work_experience import WorkExperienceDTO
from shared.presentation.datetime_fields import to_domain_timestamp

# ── Command ────────────────────────────────────────────────────────────────────

@dataclass
class UpsertCvDetailCommand:
    cv_detail: CvDetailDTO
    updated_by: uuid.UUID | None = None


# ── Result ─────────────────────────────────────────────────────────────────────

@dataclass
class UpsertCvDetailResult:
    candidate: Candidate
    cv: Cv
    work_experiences: list[WorkExperience] = field(default_factory=list)
    educations: list[Education] = field(default_factory=list)
    projects: list[Project] = field(default_factory=list)
    certificates: list[Certificate] = field(default_factory=list)
    cv_skills: list[CvSkill] = field(default_factory=list)
    cv_languages: list[CvLanguage] = field(default_factory=list)


# ── Handler ────────────────────────────────────────────────────────────────────

class UpsertCvDetailHandler:
    def __init__(
        self,
        candidate_repo: CandidateRepositoryABC,
        cv_repo: CvRepositoryABC,
        work_experience_repo: WorkExperienceRepositoryABC,
        education_repo: EducationRepositoryABC,
        project_repo: ProjectRepositoryABC,
        certificate_repo: CertificateRepositoryABC,
        skill_repo: SkillRepositoryABC,
        cv_skill_repo: CvSkillRepositoryABC,
        language_repo: LanguageRepositoryABC,
        cv_language_repo: CvLanguageRepositoryABC,
    ) -> None:
        self._candidate_repo = candidate_repo
        self._cv_repo = cv_repo
        self._we_repo = work_experience_repo
        self._edu_repo = education_repo
        self._proj_repo = project_repo
        self._cert_repo = certificate_repo
        self._skill_repo = skill_repo
        self._cv_skill_repo = cv_skill_repo
        self._lang_repo = language_repo
        self._cv_lang_repo = cv_language_repo

    async def handle(
        self, command: UpsertCvDetailCommand
    ) -> Result[UpsertCvDetailResult, Exception]:
        dto = command.cv_detail
        cv_id = uuid.UUID(dto.id)
        tenant_id = uuid.UUID(dto.tenant_id)
        updated_by = command.updated_by

        try:
            candidate = await self._upsert_candidate(dto, updated_by)
            cv = await self._upsert_cv(dto, cv_id, tenant_id, candidate.id, updated_by)
            work_experiences = await self._upsert_list(
                cv_id, tenant_id, dto.work_experiences,
                self._we_repo, self._build_work_experience, updated_by,
            )
            educations = await self._upsert_list(
                cv_id, tenant_id, dto.educations,
                self._edu_repo, self._build_education, updated_by,
            )
            projects = await self._upsert_list(
                cv_id, tenant_id, dto.projects,
                self._proj_repo, self._build_project, updated_by,
            )
            certificates = await self._upsert_list(
                cv_id, tenant_id, dto.certificates,
                self._cert_repo, self._build_certificate, updated_by,
            )
            cv_skills = await self._upsert_skills(dto, cv_id, tenant_id, updated_by)
            cv_languages = await self._upsert_languages(dto, cv_id, tenant_id, updated_by)
        except Exception as exc:
            return Err(exc)

        return Ok(UpsertCvDetailResult(
            candidate=candidate,
            cv=cv,
            work_experiences=work_experiences,
            educations=educations,
            projects=projects,
            certificates=certificates,
            cv_skills=cv_skills,
            cv_languages=cv_languages,
        ))

    # ── Candidate ──────────────────────────────────────────────────────────────

    async def _upsert_candidate(
        self, dto: CvDetailDTO, updated_by: uuid.UUID | None
    ) -> Candidate:
        """Resolve candidate theo thứ tự ưu tiên:

        1. Lookup theo email trong cùng tenant (nếu có).
        2. Lookup theo phone_number trong cùng tenant (nếu có).
        3. Nếu không tìm thấy → candidate trong DTO (placeholder đã tạo lúc upload)
           được update trực tiếp thành candidate thật.

        Khi tìm thấy candidate thật khác placeholder (khác id):
        - Update candidate thật với thông tin từ AI extract.
        - Xóa placeholder để tránh rác trong DB.
        - cv.candidate_id sẽ được reassign sang candidate thật ở _upsert_cv().
        """
        c = dto.candidate
        tenant_id = uuid.UUID(dto.tenant_id)
        placeholder_id = uuid.UUID(c.id)

        # ── 1. Lookup theo email ───────────────────────────────────────────────
        existing: Candidate | None = None
        if c.email:
            existing = await self._candidate_repo.get_by_tenant_and_email(
                tenant_id, c.email
            )

        # ── 2. Lookup theo phone ───────────────────────────────────────────────
        if existing is None and c.phone_number:
            existing = await self._candidate_repo.get_by_tenant_and_phone(
                tenant_id, c.phone_number
            )

        # ── 3. Resolve id: dùng candidate thật nếu tìm thấy, không thì giữ placeholder
        resolved_id = existing.id if existing else placeholder_id

        entity = (
            Candidate.Builder()
            .with_id(resolved_id)
            .with_tenant_id(tenant_id)
            .with_full_name(c.full_name)
            .with_email(c.email)
            .with_phone_number(c.phone_number)
            .with_address(c.address)
            .with_date_of_birth(to_domain_timestamp(c.date_of_birth))
            .with_gender(Gender(c.gender) if c.gender else None)
            .with_linked_in_url(c.linked_in_url)
            .with_github_url(c.github_url)
            .with_portfolio_url(c.portfolio_url)
            .with_updated_by(updated_by)
            .build()
        )

        if existing:
            # Candidate thật đã tồn tại → update thông tin, xóa placeholder nếu khác id
            result = await self._candidate_repo.update(entity) or existing
            if existing.id != placeholder_id:
                # placeholder không còn cần thiết — cv.candidate_id sẽ được
                # reassign sang existing.id trong _upsert_cv()
                await self._candidate_repo.delete(placeholder_id)
            return result

        # Không tìm thấy → update placeholder nếu đã có trong DB, không thì create
        updated = await self._candidate_repo.update(entity)
        if updated:
            return updated
        return await self._candidate_repo.create(entity)

    # ── Cv ─────────────────────────────────────────────────────────────────────

    async def _upsert_cv(
        self,
        dto: CvDetailDTO,
        cv_id: uuid.UUID,
        tenant_id: uuid.UUID,
        candidate_id: uuid.UUID,
        updated_by: uuid.UUID | None,
    ) -> Cv:
        existing = await self._cv_repo.get_by_id(cv_id)
        entity = (
            Cv.Builder()
            .with_id(cv_id)
            .with_tenant_id(tenant_id)
            .with_candidate_id(candidate_id)
            .with_title(dto.title)
            .with_summary(dto.summary)
            .with_total_years_of_experience(dto.total_years_of_experience)
            .with_expected_salary(dto.expected_salary)
            .with_currency(dto.currency)
            .with_available_from(to_domain_timestamp(dto.available_from))
            .with_processing_status(CvProcessingStatus(dto.processing_status))
            .with_status(CvStatus(dto.status))
            .with_updated_by(updated_by)
            .build()
        )
        if existing:
            return await self._cv_repo.update(entity) or existing
        return await self._cv_repo.create(entity)

    # ── Generic list upsert ────────────────────────────────────────────────────

    async def _upsert_list(
        self,
        cv_id: uuid.UUID,
        tenant_id: uuid.UUID,
        dto_items: list,
        repo: Any,
        builder_fn: Callable[..., Any],
        updated_by: uuid.UUID | None,
    ) -> list:
        incoming_ids = {uuid.UUID(item.id) for item in dto_items if item.id}
        existing = await repo.all_by_cv(cv_id)
        existing_ids = {e.id for e in existing}

        # Delete removed items
        for entity in existing:
            if entity.id not in incoming_ids:
                await repo.delete(entity.id)

        results = []
        for item in dto_items:
            entity = builder_fn(item, cv_id, tenant_id, updated_by)
            item_id = uuid.UUID(item.id) if item.id else None
            if item_id and item_id in existing_ids:
                updated = await repo.update(entity)
                results.append(updated or entity)
            else:
                results.append(await repo.create(entity))
        return results

    # ── Skills ─────────────────────────────────────────────────────────────────

    async def _upsert_skills(
        self,
        dto: CvDetailDTO,
        cv_id: uuid.UUID,
        tenant_id: uuid.UUID,
        updated_by: uuid.UUID | None,
    ) -> list[CvSkill]:
        # Delete all existing CvSkill for this CV then re-create
        # (simpler than tracking (cv_id, skill_id) pairs)
        await self._cv_skill_repo.delete_by_cv(cv_id)

        results = []
        for s in dto.skills:
            skill = await self._skill_repo.get_or_create(
                tenant_id=tenant_id,
                name=s.name,
                skill_type=SkillType[s.skill_type].value,
            )
            cv_skill = (
                CvSkill.Builder()
                .with_tenant_id(tenant_id)
                .with_cv_id(cv_id)
                .with_skill_id(skill.id)
                .with_years_of_experience(
                    Decimal(str(s.years_of_experience))
                    if s.years_of_experience is not None
                    else None
                )
                .with_updated_by(updated_by)
                .build()
            )
            results.append(await self._cv_skill_repo.create(cv_skill))
        return results

    # ── Languages ──────────────────────────────────────────────────────────────

    async def _upsert_languages(
        self,
        dto: CvDetailDTO,
        cv_id: uuid.UUID,
        tenant_id: uuid.UUID,
        updated_by: uuid.UUID | None,
    ) -> list[CvLanguage]:
        await self._cv_lang_repo.delete_by_cv(cv_id)

        results = []
        for lang in dto.languages:
            language = await self._lang_repo.get_or_create(
                tenant_id=tenant_id,
                name=lang.name,
                code=lang.code,
            )
            cv_lang = (
                CvLanguage.Builder()
                .with_tenant_id(tenant_id)
                .with_cv_id(cv_id)
                .with_language_id(language.id)
                .with_proficiency(
                    Proficiency(lang.proficiency) if lang.proficiency else None
                )
                .with_certificate(lang.certificate)
                .with_updated_by(updated_by)
                .build()
            )
            results.append(await self._cv_lang_repo.create(cv_lang))
        return results

    # ── Entity builders ────────────────────────────────────────────────────────

    @staticmethod
    def _build_work_experience(
        dto: WorkExperienceDTO,
        cv_id: uuid.UUID,
        tenant_id: uuid.UUID,
        updated_by: uuid.UUID | None,
    ) -> WorkExperience:
        return (
            WorkExperience.Builder()
            .with_id(uuid.UUID(dto.id) if dto.id else uuid.uuid4())
            .with_tenant_id(tenant_id)
            .with_cv_id(cv_id)
            .with_company_name(dto.company_name)
            .with_position(dto.position)
            .with_employment_type(
                EmploymentType(dto.employment_type) if dto.employment_type else None
            )
            .with_location(dto.location)
            .with_start_date(to_domain_timestamp(dto.start_date))
            .with_end_date(to_domain_timestamp(dto.end_date))
            .with_is_current(dto.is_current)
            .with_description(dto.description)
            .with_responsibilities(dto.responsibilities)
            .with_achievements(dto.achievements)
            .with_updated_by(updated_by)
            .build()
        )

    @staticmethod
    def _build_education(
        dto: EducationDTO,
        cv_id: uuid.UUID,
        tenant_id: uuid.UUID,
        updated_by: uuid.UUID | None,
    ) -> Education:
        return (
            Education.Builder()
            .with_id(uuid.UUID(dto.id) if dto.id else uuid.uuid4())
            .with_tenant_id(tenant_id)
            .with_cv_id(cv_id)
            .with_institution(dto.institution)
            .with_degree(dto.degree)
            .with_field_of_study(dto.field_of_study)
            .with_start_date(to_domain_timestamp(dto.start_date))
            .with_end_date(to_domain_timestamp(dto.end_date))
            .with_gpa(dto.gpa)
            .with_description(dto.description)
            .with_updated_by(updated_by)
            .build()
        )

    @staticmethod
    def _build_project(
        dto: ProjectDTO,
        cv_id: uuid.UUID,
        tenant_id: uuid.UUID,
        updated_by: uuid.UUID | None,
    ) -> Project:
        return (
            Project.Builder()
            .with_id(uuid.UUID(dto.id) if dto.id else uuid.uuid4())
            .with_tenant_id(tenant_id)
            .with_cv_id(cv_id)
            .with_name(dto.name)
            .with_description(dto.description)
            .with_role(dto.role)
            .with_start_date(to_domain_timestamp(dto.start_date))
            .with_end_date(to_domain_timestamp(dto.end_date))
            .with_team_size(dto.team_size)
            .with_responsibilities(dto.responsibilities)
            .with_achievements(dto.achievements)
            .with_project_url(dto.project_url)
            .with_github_url(dto.github_url)
            .with_updated_by(updated_by)
            .build()
        )

    @staticmethod
    def _build_certificate(
        dto: CertificateDTO,
        cv_id: uuid.UUID,
        tenant_id: uuid.UUID,
        updated_by: uuid.UUID | None,
    ) -> Certificate:
        return (
            Certificate.Builder()
            .with_id(uuid.UUID(dto.id) if dto.id else uuid.uuid4())
            .with_tenant_id(tenant_id)
            .with_cv_id(cv_id)
            .with_name(dto.name)
            .with_issuing_organization(dto.issuing_organization)
            .with_issue_date(to_domain_timestamp(dto.issue_date))
            .with_expiration_date(to_domain_timestamp(dto.expiration_date))
            .with_credential_id(dto.credential_id)
            .with_credential_url(dto.credential_url)
            .with_description(dto.description)
            .with_updated_by(updated_by)
            .build()
        )
