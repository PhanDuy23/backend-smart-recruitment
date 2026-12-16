"""Map loaded ORM graphs to list/detail response DTOs."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from modules.cv.infrastructure.persistence.models.tables.candidate import CandidateModel
from modules.cv.infrastructure.persistence.models.tables.certificate import (
    CertificateModel,
)
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.cv.infrastructure.persistence.models.tables.cv_file import CvFileModel
from modules.cv.infrastructure.persistence.models.tables.cv_level import CvLevelModel
from modules.cv.infrastructure.persistence.models.tables.education import EducationModel
from modules.cv.infrastructure.persistence.models.tables.project import ProjectModel
from modules.cv.infrastructure.persistence.models.tables.work_experience import (
    WorkExperienceModel,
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
from modules.cv.presentation.dtos.cv_level import CvLevelDTO
from modules.cv.presentation.dtos.cv_list_summary import (
    CvListCountsDTO,
    CvListSummaryDTO,
    SkillPreviewDTO,
)
from modules.cv.presentation.dtos.education import EducationDTO
from modules.cv.presentation.dtos.jd_cv_match import JdCvMatchDTO
from modules.cv.presentation.dtos.language import LanguageDetailDTO
from modules.cv.presentation.dtos.project import ProjectDTO
from modules.cv.presentation.dtos.skill import SkillDetailDTO
from modules.cv.presentation.dtos.work_experience import WorkExperienceDTO


def _cv_level_dto(
    cv: CvModel, levels: dict[UUID, CvLevelModel | None]
) -> CvLevelDTO | None:
    if not cv.cv_level_id:
        return None
    model = levels.get(cv.cv_level_id)
    if not model:
        return None
    return CvLevelDTO(
        id=str(model.id),
        name=model.name,
        description=model.description,
        order=model.order,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def _candidate_dto(candidate: CandidateModel) -> CandidateDTO:
    return CandidateDTO(
        id=str(candidate.id),
        full_name=candidate.full_name,
        email=candidate.email,
        phone_number=candidate.phone_number,
        address=candidate.address,
        date_of_birth=candidate.date_of_birth,
        gender=candidate.gender.value if candidate.gender else None,
        linked_in_url=candidate.linked_in_url,
        github_url=candidate.github_url,
        portfolio_url=candidate.portfolio_url,
        created_at=candidate.created_at,
        updated_at=candidate.updated_at,
    )


def _work_experience_dto(we: WorkExperienceModel) -> WorkExperienceDTO:
    return WorkExperienceDTO(
        id=str(we.id),
        company_name=we.company_name,
        position=we.position,
        employment_type=we.employment_type.value if we.employment_type else None,
        location=we.location,
        start_date=we.start_date,
        end_date=we.end_date,
        is_current=we.is_current,
        description=we.description,
        responsibilities=we.responsibilities,
        achievements=we.achievements,
        duration_months=we.duration_months,
        skills_canonical=we.skills_canonical or [],
        domains=we.domains or [],
        technical_focus=we.technical_focus or [],
        depth_evaluation=we.depth_evaluation,
        created_at=we.created_at,
        updated_at=we.updated_at,
    )


def _education_dto(edu: EducationModel) -> EducationDTO:
    return EducationDTO(
        id=str(edu.id),
        institution=edu.institution,
        degree=edu.degree,
        field_of_study=edu.field_of_study,
        start_date=edu.start_date,
        end_date=edu.end_date,
        gpa=edu.gpa,
        description=edu.description,
        is_tech_major=edu.is_tech_major,
        gpa_scale=float(edu.gpa_scale) if edu.gpa_scale is not None else None,
        created_at=edu.created_at,
        updated_at=edu.updated_at,
    )


def _project_dto(project: ProjectModel) -> ProjectDTO:
    return ProjectDTO(
        id=str(project.id),
        name=project.name,
        description=project.description,
        role=project.role,
        start_date=project.start_date,
        end_date=project.end_date,
        team_size=project.team_size,
        responsibilities=project.responsibilities,
        achievements=project.achievements,
        project_url=project.project_url,
        github_url=project.github_url,
        duration_months=project.duration_months,
        has_public_repo=project.has_public_repo,
        skills_canonical=project.skills_canonical or [],
        domains=project.domains or [],
        technical_focus=project.technical_focus or [],
        depth_evaluation=project.depth_evaluation,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def _certificate_dto(cert: CertificateModel) -> CertificateDTO:
    return CertificateDTO(
        id=str(cert.id),
        name=cert.name,
        issuing_organization=cert.issuing_organization,
        issue_date=cert.issue_date,
        expiration_date=cert.expiration_date,
        credential_id=cert.credential_id,
        credential_url=cert.credential_url,
        description=cert.description,
        credibility_tier=cert.credibility_tier,
        created_at=cert.created_at,
        updated_at=cert.updated_at,
    )


def _cv_file_dto(file: CvFileModel) -> CvFileDTO:
    return CvFileDTO(
        id=str(file.id),
        cv_id=str(file.cv_id),
        file_name=file.file_name,
        file_path=file.file_path,
        file_type=file.file_type.value,
        file_size=file.file_size,
        processing_status=file.processing_status.value,
        is_primary=file.is_primary,
        created_at=file.created_at,
        updated_at=file.updated_at,
    )


def _skills_detail(cv: CvModel) -> list[SkillDetailDTO]:
    items: list[SkillDetailDTO] = []
    for cv_skill in cv.cv_skills:
        if cv_skill.skill is None:
            continue
        items.append(
            SkillDetailDTO.from_entities(
                cv_skill.to_entity(), cv_skill.skill.to_entity()
            )
        )
    return items


def _languages_detail(cv: CvModel) -> list[LanguageDetailDTO]:
    items: list[LanguageDetailDTO] = []
    for cv_lang in cv.cv_languages:
        if cv_lang.language is None:
            continue
        items.append(
            LanguageDetailDTO.from_entities(
                cv_lang.to_entity(), cv_lang.language.to_entity()
            )
        )
    return items


def _pick_current_work(cv: CvModel) -> WorkExperienceDTO | None:
    experiences = list(cv.work_experiences)
    if not experiences:
        return None
    current = [we for we in experiences if we.is_current]
    pool = current or experiences
    pool.sort(
        key=lambda we: we.start_date or datetime.min.replace(tzinfo=UTC),
        reverse=True,
    )
    return _work_experience_dto(pool[0])


def _skills_preview(cv: CvModel, limit: int = 5) -> list[SkillPreviewDTO]:
    skills = _skills_detail(cv)
    skills.sort(
        key=lambda s: Decimal(s.months_of_experience or 0),
        reverse=True,
    )
    return [
        SkillPreviewDTO(
            name=s.name,
            skill_type=s.skill_type,
            months_of_experience=s.months_of_experience,
        )
        for s in skills[:limit]
    ]


def _primary_file(cv: CvModel) -> CvFileDTO | None:
    files = cv.files
    if not files:
        return None
    primary = next((f for f in files if f.is_primary), files[0])
    return _cv_file_dto(primary)


def to_cv_detail_dto(
    cv: CvModel,
    levels: dict[UUID, CvLevelModel | None],
    jd_match: JdCvMatchDTO | None = None,
) -> CvDetailDTO:
    if cv.candidate is None:
        msg = f'CV {cv.id} has no candidate loaded'
        raise ValueError(msg)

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
        created_at=cv.created_at,
        updated_at=cv.updated_at,
        level=cv.level,
        candidate=_candidate_dto(cv.candidate),
        cv_level=_cv_level_dto(cv, levels),
        files=[_cv_file_dto(f) for f in cv.files],
        work_experiences=[_work_experience_dto(we) for we in cv.work_experiences],
        educations=[_education_dto(e) for e in cv.educations],
        projects=[_project_dto(p) for p in cv.projects],
        certificates=[_certificate_dto(c) for c in cv.certificates],
        skills=_skills_detail(cv),
        languages=_languages_detail(cv),
        jd_match=jd_match,
        experience_stats=exp_stats,
        proven_skills=proven,
        red_flags=flags,
        final_score=float(cv.final_score) if cv.final_score is not None else None,
        score=cv.score,
    )


def to_cv_list_basic_dto(
    cv: CvModel,
    levels: dict[UUID, CvLevelModel | None],
    *,
    include_final_score: bool = True,
    jd_match: JdCvMatchDTO | None = None,
) -> CvListSummaryDTO:
    """Lightweight mapper for `expand='basic'` — avoids reading deferred JSONBs and child lists."""
    if cv.candidate is None:
        msg = f'CV {cv.id} has no candidate loaded'
        raise ValueError(msg)

    return CvListSummaryDTO(
        id=str(cv.id),
        recruitment_session_id=cv.recruitment_session_id,
        title=cv.title,
        summary=cv.summary,
        note=cv.note,
        interview_schedule=cv.interview_schedule,
        interview_mode=cv.interview_mode,
        interview_location=cv.interview_location,
        total_months_of_experience=cv.total_months_of_experience,
        processing_status=cv.processing_status.value,
        error_reason=cv.error_reason,
        status=cv.status.value,
        level=cv.level,
        created_at=cv.created_at,
        updated_at=cv.updated_at,
        final_score=(
            float(cv.final_score)
            if include_final_score and cv.final_score is not None
            else None
        ),
        candidate=_candidate_dto(cv.candidate),
        cv_level=_cv_level_dto(cv, levels),
        primary_file=_primary_file(cv),
        current_work=None,
        skills_preview=[],
        counts=CvListCountsDTO(
            files=len(cv.files),
            work_experiences=0,
            educations=0,
            projects=0,
            certificates=0,
            skills=0,
            languages=0,
        ),
        jd_match=jd_match,
    )


def to_cv_list_summary_dto(
    cv: CvModel,
    levels: dict[UUID, CvLevelModel | None],
    jd_match: JdCvMatchDTO | None = None,
) -> CvListSummaryDTO:
    if cv.candidate is None:
        msg = f'CV {cv.id} has no candidate loaded'
        raise ValueError(msg)

    return CvListSummaryDTO(
        id=str(cv.id),
        recruitment_session_id=cv.recruitment_session_id,
        title=cv.title,
        summary=cv.summary,
        note=cv.note,
        interview_schedule=cv.interview_schedule,
        interview_mode=cv.interview_mode,
        interview_location=cv.interview_location,
        total_months_of_experience=cv.total_months_of_experience,
        processing_status=cv.processing_status.value,
        error_reason=cv.error_reason,
        status=cv.status.value,
        level=cv.level,
        created_at=cv.created_at,
        updated_at=cv.updated_at,
        final_score=float(cv.final_score) if cv.final_score is not None else None,
        candidate=_candidate_dto(cv.candidate),
        cv_level=_cv_level_dto(cv, levels),
        primary_file=_primary_file(cv),
        current_work=_pick_current_work(cv),
        skills_preview=_skills_preview(cv),
        counts=CvListCountsDTO(
            files=len(cv.files),
            work_experiences=len(cv.work_experiences),
            educations=len(cv.educations),
            projects=len(cv.projects),
            certificates=len(cv.certificates),
            skills=len(cv.cv_skills),
            languages=len(cv.cv_languages),
        ),
        jd_match=jd_match,
    )
