"""Base service — DB helpers và to_response() dùng chung giữa HM và HR service."""

from uuid import UUID

from sqlalchemy import select
from sqlactive import DBConnection

from modules.job_description.dtos import (
    CertificationsRequirementDTO,
    ContactInfoDTO,
    EducationRequirementDTO,
    ExperienceRangeDTO,
    JdResponse,
    LanguageRequirementDTO,
    MustHaveSkillDTO,
    NiceToHaveSkillDTO,
    SkillOrGroupDTO,
    ScoringWeightsDTO,
    SkillsConfigResponseDTO,
    WorkplaceDTO,
)
from modules.job_description.errors import JdDomainError
from modules.recruitment_sessions.models import JobDescriptionModel

# Các trạng thái JD mà HR được phép nhìn thấy
HR_VISIBLE_STATUSES = (
    'PENDING_COMPLETION',
    'COMPLETED',
    'APPROVED',
    'REJECTED',
    'REQUESTED_CHANGES',
)


class BaseJdService:
    def __init__(self, conn: DBConnection) -> None:
        self.conn = conn

    # ------------------------------------------------------------------
    # Query helpers
    # ------------------------------------------------------------------

    async def _get_owned(
        self,
        session,
        actor_id: UUID,
        jd_id: UUID,
        *,
        lock: bool = False,
    ) -> JobDescriptionModel:
        """Lấy JD theo id và xác nhận ownership (created_by == actor_id).

        Raise 404 nếu không tìm thấy hoặc không phải owner.
        """
        query = select(JobDescriptionModel).where(
            JobDescriptionModel.id == jd_id,
            JobDescriptionModel.created_by == actor_id,
        )
        if lock:
            query = query.with_for_update()
        jd = (await session.execute(query)).scalar_one_or_none()
        if jd is None:
            raise JdDomainError(404, 'Không tìm thấy JD của bạn.')
        return jd

    async def _get_submitted(
        self,
        session,
        jd_id: UUID,
        *,
        lock: bool = False,
    ) -> JobDescriptionModel:
        """Lấy JD đã được HM gửi (visible với HR).

        Raise 404 nếu không tìm thấy hoặc JD còn đang DRAFT.
        """
        query = select(JobDescriptionModel).where(
            JobDescriptionModel.id == jd_id,
            JobDescriptionModel.status.in_(HR_VISIBLE_STATUSES),
        )
        if lock:
            query = query.with_for_update()
        jd = (await session.execute(query)).scalar_one_or_none()
        if jd is None:
            raise JdDomainError(404, 'Không tìm thấy JD đã được HM gửi.')
        return jd


# ---------------------------------------------------------------------------
# Mapping helper — dùng ở cả 2 service
# ---------------------------------------------------------------------------


def to_response(jd: JobDescriptionModel) -> JdResponse:
    """Ánh xạ ORM model → JdResponse DTO."""
    must_have = [MustHaveSkillDTO(**s) for s in (jd.must_have_skills or [])]
    nice_to_have = [NiceToHaveSkillDTO(**s) for s in (jd.nice_to_have_skills or [])]

    return JdResponse(
        id=jd.id,
        role=jd.role,
        level=jd.level,
        workplace=WorkplaceDTO(
            employment_type=jd.employment_type,
            work_mode=jd.work_mode,
            work_location=jd.work_location,
        ),
        experience_range=ExperienceRangeDTO(
            min_experience_months=jd.min_experience_months,
            max_experience_months=jd.max_experience_months,
        ),
        skills_config=SkillsConfigResponseDTO(
            must_have_skills=must_have,
            nice_to_have_skills=nice_to_have,
            skill_or_groups=[
                SkillOrGroupDTO(**g) for g in (jd.skill_or_groups or [])
            ],
        ),
        domains=jd.domains or [],
        technical_focus=jd.technical_focus or [],
        description=jd.description,
        benefits=jd.benefits,
        education=EducationRequirementDTO(**(jd.education or {})),
        languages=[LanguageRequirementDTO(**lang) for lang in (jd.languages or [])],
        certifications=CertificationsRequirementDTO(**(jd.certifications or {})),
        scoring_weights=ScoringWeightsDTO(**(jd.scoring_weights or {})),
        contact_info=ContactInfoDTO(
            contact_email=jd.contact_email,
            contact_phone=jd.contact_phone,
            application_instructions=jd.application_instructions,
        ),
        status=jd.status,
        parse_status=jd.parse_status,
        reason=jd.reason,
        created_by=jd.created_by,
        created_at=jd.created_at,
        updated_at=jd.updated_at,
    )
