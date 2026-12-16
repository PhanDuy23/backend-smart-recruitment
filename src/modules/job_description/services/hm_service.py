"""Hiring Manager service — tạo, đọc, cập nhật, gửi và xóa JD."""

import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlactive import DBConnection

from modules.ai.extract.application.services.jd_extraction import (
    JdExtractionService,
)
from modules.ai.extract.domain.exceptions import (
    ExtractionConfigError,
    ExtractionInputError,
    ExtractionOutputError,
    ExtractionTimeoutError,
    ExtractionUnavailableError,
)
from modules.ai.extract.domain.extracted_jd import ExtractedJdData
from modules.job_description.dtos import (
    AutoFillJdRequest,
    AutoFillJdResponse,
    CertificationsRequirementDTO,
    CreateJdRequest,
    EducationRequirementDTO,
    ExperienceRangeDTO,
    JdResponse,
    JdStatus,
    LanguageRequirementDTO,
    MustHaveSkillDTO,
    NiceToHaveSkillDTO,
    SkillOrGroupDTO,
    SkillsConfigResponseDTO,
    UpdateJdRequest,
    WorkplaceDTO,
)
from modules.job_description.errors import JdDomainError
from modules.job_description.services.base import BaseJdService, to_response
from modules.recruitment_sessions.models import JdApprovalEventModel, JobDescriptionModel
from modules.ai.embed.dto.jd_embed_input import JdEmbedInputDTO
from modules.ai.embed.jd_embedding_main import build_jd_embed_input
from modules.ai.embed.schedule_embed import schedule_embedding_jd
from modules.notifications.events import notify_jd
from shared.skill_canonical import resolve_skill_canonical

logger = logging.getLogger(__name__)


class HiringManagerJdService(BaseJdService):

    def __init__(
        self, conn: DBConnection, jd_extractor: JdExtractionService
    ) -> None:
        super().__init__(conn)
        self.jd_extractor = jd_extractor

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

    async def create(
        self,
        actor_id: UUID,
        dto: CreateJdRequest,
    ) -> JdResponse:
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
                skill_or_groups=[
                    g.model_dump() for g in dto.skills_config.skill_or_groups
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
        self,
        actor_id: UUID,
        jd_id: UUID,
        dto: UpdateJdRequest,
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
                jd.skill_or_groups = [g.model_dump() for g in sc.skill_or_groups]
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

    async def submit(
        self,
        actor_id: UUID,
        jd_id: UUID,
        *,
        background_tasks: Any | None = None,
    ) -> JdResponse:
        """Gửi JD cho HR xem xét.

        Idempotent nếu đã PENDING_COMPLETION (không chạy lại embed).
        Validate role và level không được trống trước khi gửi.
        """
        embed_input: JdEmbedInputDTO | None = None
        async with self.conn.async_sessionmaker() as session, session.begin():
            jd = await self._get_owned(session, actor_id, jd_id, lock=True)

            if jd.status == 'PENDING_COMPLETION':
                response = to_response(jd)
            elif jd.status not in ('DRAFT', 'REQUESTED_CHANGES'):
                raise JdDomainError(
                    409,
                    'Chỉ được gửi JD đang nháp hoặc có yêu cầu chỉnh sửa.',
                )
            else:
                if not str(jd.role or '').strip():
                    raise JdDomainError(
                        422, 'Vị trí tuyển dụng (role) không được để trống.'
                    )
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
                embed_input = build_jd_embed_input(jd)
                response = to_response(jd)

        if embed_input is not None:
            schedule_embedding_jd(
                self.conn,
                embed_input,
                background_tasks=background_tasks,
            )
        return response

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

    async def auto_fill(self, actor_id: UUID, dto: AutoFillJdRequest) -> AutoFillJdResponse:
        """Trích xuất thông tin JD từ description thô bằng LLM.

        Không lưu DB — HM xem xét kết quả rồi gọi create() để tạo chính thức.
        """
        try:
            data = await self.jd_extractor.extract(dto.description)
        except ExtractionInputError as error:
            raise JdDomainError(422, str(error)) from None
        except ExtractionConfigError as error:
            raise JdDomainError(503, str(error)) from None
        except (
            ExtractionTimeoutError,
            ExtractionUnavailableError,
        ) as error:
            raise JdDomainError(503, str(error)) from None
        except ExtractionOutputError:
            raise JdDomainError(
                502,
                'Không trích xuất được JD từ mô tả này; vui lòng thử lại.',
            ) from None

        return self._to_auto_fill_response(actor_id, dto, data)

    @staticmethod
    def _canonical(name: str, llm_canonical: str | None) -> str:
        """Chuẩn hóa canonical qua bảng synonym dùng chung với CV.

        Đảm bảo JD và CV cùng vocabulary khi matching kỹ năng.
        """
        from_name = resolve_skill_canonical(name)
        if from_name:
            return from_name
        return resolve_skill_canonical(llm_canonical or '') or (llm_canonical or name.strip().lower().replace(' ', '_'))

    def _to_auto_fill_response(
        self,
        actor_id: UUID,
        dto: AutoFillJdRequest,
        data: ExtractedJdData,
    ) -> AutoFillJdResponse:
        """Map ExtractedJdData → AutoFillJdResponse."""
        workplace = data.workplace
        experience = data.experience_range
        skills = data.skills_config

        return AutoFillJdResponse(
            role=data.role,
            level=data.level,
            workplace=WorkplaceDTO(
                employment_type=workplace.employment_type,
                work_mode=workplace.work_mode,
                work_location=workplace.work_location,
            ),
            experience_range=ExperienceRangeDTO(
                min_experience_months=experience.min_experience_months,
                max_experience_months=experience.max_experience_months,
            ),
            skills_config=SkillsConfigResponseDTO(
                must_have_skills=[
                    MustHaveSkillDTO(
                        name=s.name,
                        canonical=self._canonical(s.name, s.canonical),
                        min_proficiency=s.min_proficiency,
                    )
                    for s in skills.must_have_skills
                ],
                nice_to_have_skills=[
                    NiceToHaveSkillDTO(
                        name=s.name,
                        canonical=self._canonical(s.name, s.canonical),
                    )
                    for s in skills.nice_to_have_skills
                ],
                skill_or_groups=[
                    SkillOrGroupDTO(
                        group_name=g.group_name,
                        min_match=g.min_match,
                        options=[
                            [
                                resolve_skill_canonical(token) or token
                                for token in branch
                                if token
                            ]
                            for branch in (g.options or [])
                        ],
                    )
                    for g in skills.skill_or_groups
                ],
            ),
            domains=data.domains,
            technical_focus=data.technical_focus,
            education=EducationRequirementDTO(
                required_degree=data.education.required_degree,
                preferred_majors=data.education.preferred_majors,
                is_strict=data.education.is_strict,
            ),
            languages=[
                LanguageRequirementDTO(
                    language=lang.language,
                    requirement_type=lang.requirement_type,
                    min_level=lang.min_level,
                )
                for lang in data.languages
            ],
            certifications=CertificationsRequirementDTO(
                required=data.certifications.required,
                preferred=data.certifications.preferred,
            ),
        )

