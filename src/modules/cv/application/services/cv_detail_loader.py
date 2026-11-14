"""Load CvDetailDTO from repositories (tests + any code path without ORM graph)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from modules.cv.domain.interfaces.candidate_repository import CandidateRepositoryABC
from modules.cv.domain.interfaces.certificate_repository import CertificateRepositoryABC
from modules.cv.domain.interfaces.cv_file_repository import CvFileRepositoryABC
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
from modules.cv.presentation.dtos.candidate import CandidateDTO
from modules.cv.presentation.dtos.certificate import CertificateDTO
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO
from modules.cv.presentation.dtos.cv_file import CvFileDTO
from modules.cv.presentation.dtos.education import EducationDTO
from modules.cv.presentation.dtos.language import LanguageDetailDTO
from modules.cv.presentation.dtos.project import ProjectDTO
from modules.cv.presentation.dtos.skill import SkillDetailDTO
from modules.cv.presentation.dtos.work_experience import WorkExperienceDTO
from shared.presentation.datetime_fields import to_api_datetime


class RepositoryCvDetailLoader:
    def __init__(
        self,
        cv_repo: CvRepositoryABC,
        candidate_repo: CandidateRepositoryABC,
        cv_file_repo: CvFileRepositoryABC,
        work_experience_repo: WorkExperienceRepositoryABC,
        education_repo: EducationRepositoryABC,
        project_repo: ProjectRepositoryABC,
        certificate_repo: CertificateRepositoryABC,
        cv_skill_repo: CvSkillRepositoryABC,
        skill_repo: SkillRepositoryABC,
        cv_language_repo: CvLanguageRepositoryABC,
        language_repo: LanguageRepositoryABC,
    ) -> None:
        self._cv_repo = cv_repo
        self._candidate_repo = candidate_repo
        self._cv_file_repo = cv_file_repo
        self._we_repo = work_experience_repo
        self._edu_repo = education_repo
        self._proj_repo = project_repo
        self._cert_repo = certificate_repo
        self._cv_skill_repo = cv_skill_repo
        self._skill_repo = skill_repo
        self._cv_lang_repo = cv_language_repo
        self._lang_repo = language_repo

    async def load(self, cv_id: UUID) -> CvDetailDTO | None:
        cv = await self._cv_repo.get_by_id(cv_id)
        if cv is None:
            return None
        candidate = await self._candidate_repo.get_by_id(cv.candidate_id)
        if candidate is None:
            return None

        files = [
            CvFileDTO.from_entity(item)
            for item in await self._cv_file_repo.all_by_cv(cv_id)
        ]
        work_experiences = [
            WorkExperienceDTO.from_entity(item)
            for item in await self._we_repo.all_by_cv(cv_id)
        ]
        educations = [
            EducationDTO.from_entity(item)
            for item in await self._edu_repo.all_by_cv(cv_id)
        ]
        projects = [
            ProjectDTO.from_entity(item)
            for item in await self._proj_repo.all_by_cv(cv_id)
        ]
        certificates = [
            CertificateDTO.from_entity(item)
            for item in await self._cert_repo.all_by_cv(cv_id)
        ]

        skills: list[SkillDetailDTO] = []
        for cv_skill in await self._cv_skill_repo.all_by_cv(cv_id):
            skill = await self._skill_repo.get_by_id(cv_skill.skill_id)
            if skill is None:
                continue
            skills.append(SkillDetailDTO.from_entities(cv_skill, skill))

        languages: list[LanguageDetailDTO] = []
        for cv_lang in await self._cv_lang_repo.all_by_cv(cv_id):
            language = await self._lang_repo.get_by_id(cv_lang.language_id)
            if language is None:
                continue
            languages.append(LanguageDetailDTO.from_entities(cv_lang, language))

        now = datetime.now(UTC)
        return CvDetailDTO(
            id=str(cv.id),
            recruitment_session_id=cv.recruitment_session_id,
            title=cv.title,
            summary=cv.summary,
            note=cv.note,
            interview_schedule=cv.interview_schedule,
            total_months_of_experience=cv.total_months_of_experience,
            expected_salary=cv.expected_salary,
            currency=cv.currency,
            available_from=to_api_datetime(cv.available_from),
            processing_status=cv.processing_status.value,
            status=cv.status.value,
            created_at=to_api_datetime(cv.created_at) or now,
            updated_at=to_api_datetime(cv.updated_at) or now,
            candidate=CandidateDTO.from_entity(candidate),
            cv_level=None,
            files=files,
            work_experiences=work_experiences,
            educations=educations,
            projects=projects,
            certificates=certificates,
            skills=skills,
            languages=languages,
            jd_match=None,
        )
