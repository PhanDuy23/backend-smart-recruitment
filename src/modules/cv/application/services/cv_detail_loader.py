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
from modules.cv.presentation.dtos.cv_detail import (
    CvDetailDTO,
    ExperienceStatsDTO,
    ProvenSkillDTO,
    RedFlagsDTO,
)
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

    async def _load_skills(self, cv_id: UUID) -> list[SkillDetailDTO]:
        cv_skills = await self._cv_skill_repo.all_by_cv(cv_id)
        if not cv_skills:
            return []
        skill_map = await self._skill_repo.get_by_ids(
            [cv_skill.skill_id for cv_skill in cv_skills]
        )
        return [
            SkillDetailDTO.from_entities(cv_skill, skill_map[cv_skill.skill_id])
            for cv_skill in cv_skills
            if cv_skill.skill_id in skill_map
        ]

    async def _load_languages(self, cv_id: UUID) -> list[LanguageDetailDTO]:
        cv_langs = await self._cv_lang_repo.all_by_cv(cv_id)
        if not cv_langs:
            return []
        language_map = await self._lang_repo.get_by_ids(
            [cv_lang.language_id for cv_lang in cv_langs]
        )
        return [
            LanguageDetailDTO.from_entities(cv_lang, language_map[cv_lang.language_id])
            for cv_lang in cv_langs
            if cv_lang.language_id in language_map
        ]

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

        skills = await self._load_skills(cv_id)
        languages = await self._load_languages(cv_id)

        now = datetime.now(UTC)
        exp_stats = None
        if cv.experience_stats:
            exp_stats = ExperienceStatsDTO(**cv.experience_stats)
        proven = [ProvenSkillDTO(**p) for p in (cv.proven_skills or [])]
        flags = None
        if cv.red_flags:
            flags = RedFlagsDTO(**cv.red_flags)

        return CvDetailDTO(
            id=str(cv.id),
            recruitment_session_id=cv.recruitment_session_id,
            title=cv.title,
            summary=cv.summary,
            note=cv.note,
            interview_schedule=cv.interview_schedule,
            interview_mode=cv.interview_mode,
            interview_location=cv.interview_location,
            total_months_of_experience=cv.total_months_of_experience,
            expected_salary=None,
            currency=None,
            available_from=None,
            processing_status=cv.processing_status.value,
            error_reason=cv.error_reason,
            status=cv.status.value,
            created_at=to_api_datetime(cv.created_at) or now,
            updated_at=to_api_datetime(cv.updated_at) or now,
            level=cv.level,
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
            experience_stats=exp_stats,
            proven_skills=proven,
            red_flags=flags,
            final_score=float(cv.final_score) if cv.final_score is not None else None,
            score=cv.score,
        )
