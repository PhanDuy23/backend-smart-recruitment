"""Hiring Manager service — tạo, đọc, cập nhật, gửi và xóa JD."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, or_, select

from modules.job_description.dtos import (
    AutoFillJdRequest,
    CreateJdRequest,
    JdResponse,
    JdStatus,
    UpdateJdRequest,
)
from modules.job_description.errors import JdDomainError
from modules.job_description.services.base import BaseJdService, to_response
from modules.recruitment_sessions.models import JdApprovalEventModel, JobDescriptionModel
from modules.notifications.events import notify_jd


class HiringManagerJdService(BaseJdService):

    # ------------------------------------------------------------------
    # List
    # ------------------------------------------------------------------

    async def list_jds(
        self,
        actor_id: UUID,
        page: int,
        page_size: int,
        status: JdStatus | None,
        search: str,
    ) -> dict:
        conditions = [JobDescriptionModel.created_by == actor_id]

        if status:
            conditions.append(JobDescriptionModel.status == status)

        if search:
            pattern = (
                '%'
                + search.replace('!', '!!').replace('%', '!%').replace('_', '!_')
                + '%'
            )
            conditions.append(
                or_(
                    JobDescriptionModel.role.ilike(pattern, escape='!'),
                    JobDescriptionModel.description.ilike(pattern, escape='!'),
                )
            )

        async with self.conn.async_sessionmaker() as session:
            total = (
                await session.execute(
                    select(func.count())
                    .select_from(JobDescriptionModel)
                    .where(*conditions)
                )
            ).scalar_one()

            rows = (
                (
                    await session.execute(
                        select(JobDescriptionModel)
                        .where(*conditions)
                        .order_by(
                            JobDescriptionModel.created_at.desc(),
                            JobDescriptionModel.id,
                        )
                        .offset((page - 1) * page_size)
                        .limit(page_size)
                    )
                )
                .scalars()
                .all()
            )

        return dict(
            items=[to_response(jd) for jd in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    # ------------------------------------------------------------------
    # Detail
    # ------------------------------------------------------------------

    async def get_jd(self, actor_id: UUID, jd_id: UUID) -> JdResponse:
        async with self.conn.async_sessionmaker() as session:
            jd = await self._get_owned(session, actor_id, jd_id)
            return to_response(jd)

    async def _get_jd_model(self, actor_id: UUID, jd_id: UUID) -> JobDescriptionModel:
        """Trả thẳng ORM model — dùng nội bộ cho PDF export."""
        async with self.conn.async_sessionmaker() as session:
            return await self._get_owned(session, actor_id, jd_id)

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------

    async def create(self, actor_id: UUID, dto: CreateJdRequest) -> JdResponse:
        """Tạo mới JD ở trạng thái DRAFT. Thông tin liên lạc/phúc lợi để HR bổ sung."""
        async with self.conn.async_sessionmaker() as session, session.begin():
            jd = JobDescriptionModel(
                role=dto.role,
                level=dto.level,
                description=dto.description,
                required_experience='',
                # Workplace
                employment_type=dto.workplace.employment_type,
                work_mode=dto.workplace.work_mode,
                work_location=dto.workplace.work_location,
                # Experience range
                min_experience_months=dto.experience_range.min_experience_months,
                max_experience_months=dto.experience_range.max_experience_months,
                # Skills — flat list tổng hợp để tương thích cũ
                skills=(
                    [s.name for s in dto.skills_config.must_have_skills]
                    + [s.name for s in dto.skills_config.nice_to_have_skills]
                ),
                must_have_skills=[
                    s.model_dump() for s in dto.skills_config.must_have_skills
                ],
                nice_to_have_skills=[
                    s.model_dump() for s in dto.skills_config.nice_to_have_skills
                ],
                # Ngữ cảnh
                domains=dto.domains,
                technical_focus=dto.technical_focus,
                # Học vấn / ngoại ngữ / chứng chỉ
                education=dto.education.model_dump(),
                languages=[lang.model_dump() for lang in dto.languages],
                certifications=dto.certifications.model_dump(),
                # Trọng số
                scoring_weights=dto.scoring_weights.model_dump(),
                # Trạng thái — luôn DRAFT, không nhận từ client
                status='DRAFT',
                parse_status='PENDING',
                created_by=actor_id,
            )
            session.add(jd)
            await session.flush()
            await session.refresh(jd)
            return to_response(jd)

    # ------------------------------------------------------------------
    # Update (patch)
    # ------------------------------------------------------------------

    async def update(
        self, actor_id: UUID, jd_id: UUID, dto: UpdateJdRequest
    ) -> JdResponse:
        """Cập nhật nội dung JD. Chỉ ghi trường có mặt trong request body."""
        async with self.conn.async_sessionmaker() as session, session.begin():
            jd = await self._get_owned(session, actor_id, jd_id, lock=True)

            if jd.status not in ('DRAFT', 'REQUESTED_CHANGES'):
                raise JdDomainError(
                    409,
                    'Chỉ được sửa JD đang nháp hoặc có yêu cầu chỉnh sửa.',
                )

            fields = dto.model_fields_set

            if 'role' in fields and dto.role is not None:
                jd.role = dto.role
            if 'level' in fields and dto.level is not None:
                jd.level = dto.level
            if 'description' in fields and dto.description is not None:
                jd.description = dto.description

            if 'workplace' in fields and dto.workplace is not None:
                wp = dto.workplace
                if wp.employment_type is not None:
                    jd.employment_type = wp.employment_type
                if wp.work_mode is not None:
                    jd.work_mode = wp.work_mode
                if wp.work_location is not None:
                    jd.work_location = wp.work_location

            if 'experience_range' in fields and dto.experience_range is not None:
                er = dto.experience_range
                if er.min_experience_months is not None:
                    jd.min_experience_months = er.min_experience_months
                if er.max_experience_months is not None:
                    jd.max_experience_months = er.max_experience_months

            if 'skills_config' in fields and dto.skills_config is not None:
                sc = dto.skills_config
                jd.must_have_skills = [s.model_dump() for s in sc.must_have_skills]
                jd.nice_to_have_skills = [s.model_dump() for s in sc.nice_to_have_skills]
                jd.skills = (
                    [s.name for s in sc.must_have_skills]
                    + [s.name for s in sc.nice_to_have_skills]
                )

            if 'domains' in fields and dto.domains is not None:
                jd.domains = dto.domains
            if 'technical_focus' in fields and dto.technical_focus is not None:
                jd.technical_focus = dto.technical_focus
            if 'education' in fields and dto.education is not None:
                jd.education = dto.education.model_dump()
            if 'languages' in fields and dto.languages is not None:
                jd.languages = [lang.model_dump() for lang in dto.languages]
            if 'certifications' in fields and dto.certifications is not None:
                jd.certifications = dto.certifications.model_dump()
            if 'scoring_weights' in fields and dto.scoring_weights is not None:
                jd.scoring_weights = dto.scoring_weights.model_dump()

            jd.updated_at = datetime.now(UTC)
            await session.flush()
            await session.refresh(jd)
            return to_response(jd)

    # ------------------------------------------------------------------
    # Submit
    # ------------------------------------------------------------------

    async def submit(self, actor_id: UUID, jd_id: UUID) -> JdResponse:
        """Gửi JD cho HR xem xét.

        Idempotent nếu đã PENDING_COMPLETION.
        Validate role và level không được trống trước khi gửi.
        """
        async with self.conn.async_sessionmaker() as session, session.begin():
            jd = await self._get_owned(session, actor_id, jd_id, lock=True)

            # Idempotent
            if jd.status == 'PENDING_COMPLETION':
                return to_response(jd)

            if jd.status not in ('DRAFT', 'REQUESTED_CHANGES'):
                raise JdDomainError(
                    409,
                    'Chỉ được gửi JD đang nháp hoặc có yêu cầu chỉnh sửa.',
                )

            if not str(jd.role or '').strip():
                raise JdDomainError(422, 'Vị trí tuyển dụng (role) không được để trống.')
            if not str(jd.level or '').strip():
                raise JdDomainError(422, 'Cấp bậc (level) không được để trống.')

            now = datetime.now(UTC)
            jd.status = 'PENDING_COMPLETION'
            jd.updated_at = now

            session.add(
                JdApprovalEventModel(
                    jd_id=jd.id,
                    actor_id=actor_id,
                    action='SUBMITTED',
                    reason='Hiring Manager gửi HR xem xét JD.',
                    created_at=now,
                )
            )
            await notify_jd(session, jd, actor_id, 'SUBMITTED')

            await session.flush()
            await session.refresh(jd)
            return to_response(jd)

    # ------------------------------------------------------------------
    # Delete (chỉ DRAFT)
    # ------------------------------------------------------------------

    async def delete(self, actor_id: UUID, jd_id: UUID) -> None:
        """Xóa JD bản nháp. Không được xóa JD đã gửi hoặc có session liên quan."""
        from sqlalchemy import exists
        from sqlalchemy.exc import IntegrityError

        from modules.recruitment_sessions.models import RecruitmentSessionModel

        try:
            async with self.conn.async_sessionmaker() as session, session.begin():
                jd = await self._get_owned(session, actor_id, jd_id, lock=True)

                if jd.status != 'DRAFT':
                    raise JdDomainError(409, 'Chỉ được xóa JD đang nháp.')

                has_session = (
                    await session.execute(
                        select(
                            exists().where(RecruitmentSessionModel.jd_id == jd_id)
                        )
                    )
                ).scalar_one()

                has_events = (
                    await session.execute(
                        select(
                            exists().where(JdApprovalEventModel.jd_id == jd_id)
                        )
                    )
                ).scalar_one()

                if has_session or has_events:
                    raise JdDomainError(
                        409,
                        'JD đã có phiên tuyển dụng hoặc lịch sử xử lý, không thể xóa.',
                    )

                await session.delete(jd)
        except IntegrityError:
            raise JdDomainError(409, 'JD có dữ liệu liên quan, không thể xóa.') from None

    # ------------------------------------------------------------------
    # Auto-fill từ description thô
    # ------------------------------------------------------------------

    async def auto_fill(self, dto: AutoFillJdRequest) -> JdResponse:
        """Trích xuất thông tin JD từ description thô.

        Hiện tại trả hard-coded data để kiểm thử luồng API.
        TODO: Thay bằng LLM call để phân tích dto.description và trả về
              các trường JD đã được điền tự động.
        """
        from uuid import uuid4
        from datetime import UTC, datetime
        from modules.job_description.dtos import (
            CertificationsRequirementDTO,
            ContactInfoDTO,
            EducationRequirementDTO,
            ExperienceRangeDTO,
            LanguageRequirementDTO,
            MustHaveSkillDTO,
            NiceToHaveSkillDTO,
            ScoringWeightsDTO,
            SkillsConfigResponseDTO,
            WorkplaceDTO,
        )

        # --- Hard-coded stub — sẽ thay bằng LLM output ---
        now = datetime.now(UTC)
        return JdResponse(
            id=uuid4(),
            role='Backend Developer',
            level='Middle',
            workplace=WorkplaceDTO(
                employment_type='FULL_TIME',
                work_mode='HYBRID',
                work_location='Hà Nội',
            ),
            experience_range=ExperienceRangeDTO(
                min_experience_months=24,
                max_experience_months=48,
            ),
            skills_config=SkillsConfigResponseDTO(
                must_have_skills=[
                    MustHaveSkillDTO(name='Python', canonical='python', min_proficiency='working'),
                    MustHaveSkillDTO(name='FastAPI', canonical='fastapi', min_proficiency='working'),
                    MustHaveSkillDTO(name='PostgreSQL', canonical='postgresql', min_proficiency='basic'),
                ],
                nice_to_have_skills=[
                    NiceToHaveSkillDTO(name='Redis', canonical='redis'),
                    NiceToHaveSkillDTO(name='Docker', canonical='docker'),
                ],
                skills=['Python', 'FastAPI', 'PostgreSQL', 'Redis', 'Docker'],
            ),
            domains=['Fintech', 'SaaS'],
            technical_focus=['api_design', 'database_optimization'],
            description=dto.description,
            required_experience='Tối thiểu 2 năm kinh nghiệm backend.',
            benefits=None,
            education=EducationRequirementDTO(
                required_degree='bachelor',
                preferred_majors=['Software Engineering', 'Computer Science'],
                is_strict=False,
            ),
            languages=[
                LanguageRequirementDTO(
                    language='English',
                    requirement_type='preferred_reading',
                    min_level='technical_reading',
                )
            ],
            certifications=CertificationsRequirementDTO(required=[], preferred=[]),
            scoring_weights=ScoringWeightsDTO(),
            contact_info=ContactInfoDTO(),
            status='DRAFT',
            parse_status='PENDING',
            reason=None,
            created_by=uuid4(),
            created_at=now,
            updated_at=now,
        )
