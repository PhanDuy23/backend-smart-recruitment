"""HR Manager service — xem, bổ sung thông tin và duyệt JD."""

import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import case, func, or_, select

from modules.ai.embed.dto.jd_embed_input import JdEmbedInputDTO
from modules.ai.embed.jd_embedding_main import build_jd_embed_input
from modules.ai.embed.schedule_embed import schedule_embedding_jd

from modules.job_description.dtos import (
    HrRecruitmentInfoRequest,
    JdApprovalHistoryItem,
    JdResponse,
    JdStatus,
    UpdateStatusRequest,
)
from modules.job_description.errors import JdDomainError
from modules.job_description.services.base import (
    HR_VISIBLE_STATUSES,
    BaseJdService,
    to_response,
)
from modules.recruitment_sessions.models import JdApprovalEventModel, JobDescriptionModel, RecruitmentSessionModel
from modules.notifications.events import notify_jd
from modules.users.infrastructure.persistence.models.orm import UserModel

# Mapping trạng thái → audit action label (khớp với check constraint trong DB)
_STATUS_TO_ACTION: dict[str, str] = {
    'COMPLETED': 'COMPLETED',
    'APPROVED': 'APPROVED',
    'REJECTED': 'REJECTED',
    'REQUESTED_CHANGES': 'REQUESTED_CHANGES',
}

# Trạng thái JD hợp lệ để có thể chuyển sang trạng thái đích
_VALID_FROM: dict[str, tuple[str, ...]] = {
    'COMPLETED': ('PENDING_COMPLETION',),
    'APPROVED': ('COMPLETED',),
    'REJECTED': ('PENDING_COMPLETION', 'COMPLETED'),
    'REQUESTED_CHANGES': ('PENDING_COMPLETION', 'COMPLETED'),
}


class HrManagerJdService(BaseJdService):

    # ------------------------------------------------------------------
    # List
    # ------------------------------------------------------------------

    async def list_jds(
        self,
        page: int,
        page_size: int,
        status: JdStatus | None,
        search: str,
    ) -> dict:
        conditions = [JobDescriptionModel.status.in_(HR_VISIBLE_STATUSES)]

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
                            JobDescriptionModel.updated_at.desc(),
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

    async def get_jd(self, jd_id: UUID) -> JdResponse:
        async with self.conn.async_sessionmaker() as session:
            jd = await self._get_submitted(session, jd_id)
            return to_response(jd)

    async def _get_submitted_model(self, jd_id: UUID) -> JobDescriptionModel:
        """Trả thẳng ORM model — dùng nội bộ cho PDF export."""
        async with self.conn.async_sessionmaker() as session:
            return await self._get_submitted(session, jd_id)

    # ------------------------------------------------------------------
    # Bổ sung thông tin tuyển dụng (liên lạc + phúc lợi)
    # ------------------------------------------------------------------

    async def update_recruitment_info(
        self, actor_id: UUID, jd_id: UUID, dto: HrRecruitmentInfoRequest
    ) -> JdResponse:
        """Bổ sung phúc lợi và thông tin liên lạc. Chỉ khi JD đang PENDING_COMPLETION."""
        async with self.conn.async_sessionmaker() as session, session.begin():
            jd = await self._get_submitted(session, jd_id, lock=True)

            if jd.status != 'PENDING_COMPLETION':
                raise JdDomainError(
                    409,
                    'Chỉ được bổ sung thông tin khi JD đang chờ hoàn thiện (PENDING_COMPLETION).',
                )

            fields = dto.model_fields_set
            changes: dict = {}

            def _apply(attr: str, value):
                old = getattr(jd, attr)
                if old != value:
                    changes[attr] = {'before': old, 'after': value}
                    setattr(jd, attr, value)

            if 'benefits' in fields:
                _apply('benefits', dto.benefits)
            if 'contact_email' in fields:
                _apply('contact_email', dto.contact_email)
            if 'contact_phone' in fields:
                _apply('contact_phone', dto.contact_phone)
            if 'application_instructions' in fields:
                _apply('application_instructions', dto.application_instructions)

            if changes:
                now = datetime.now(UTC)
                jd.updated_at = now
                session.add(
                    JdApprovalEventModel(
                        jd_id=jd_id,
                        actor_id=actor_id,
                        action='RECRUITMENT_INFO_UPDATED',
                        reason=json.dumps({'changes': changes}, ensure_ascii=False),
                        created_at=now,
                    )
                )
                await session.flush()
                await session.refresh(jd)

            return to_response(jd)

    # ------------------------------------------------------------------
    # Update status (complete / approve / reject / request_changes)
    # ------------------------------------------------------------------

    async def update_status(
        self,
        actor_id: UUID,
        jd_id: UUID,
        dto: UpdateStatusRequest,
        *,
        background_tasks: Any | None = None,
    ) -> JdResponse:
        """Chuyển trạng thái JD.

        COMPLETED        : HR xác nhận JD đủ thông tin (từ PENDING_COMPLETION).
                           Validate các trường bắt buộc trước khi cho phép.
        APPROVED         : HR Manager phê duyệt (từ COMPLETED).
        REJECTED         : Từ chối (từ PENDING_COMPLETION hoặc COMPLETED). Bắt buộc reason.
        REQUESTED_CHANGES: Yêu cầu HM chỉnh sửa (từ PENDING_COMPLETION hoặc COMPLETED). Bắt buộc reason.
        """
        target = dto.status
        embed_input: JdEmbedInputDTO | None = None

        async with self.conn.async_sessionmaker() as session, session.begin():
            jd = await self._get_submitted(session, jd_id, lock=True)

            # Idempotent — đã ở đúng trạng thái rồi thì trả về luôn
            if jd.status == target:
                if target in ('COMPLETED', 'APPROVED') and background_tasks is not None:
                    embed_input = build_jd_embed_input(jd)
                response = to_response(jd)
            else:
                # Validate transition hợp lệ
                allowed_from = _VALID_FROM[target]
                if jd.status not in allowed_from:
                    raise JdDomainError(
                        409,
                        f'Không thể chuyển từ {jd.status} sang {target}. '
                        f'Trạng thái hợp lệ để chuyển: {", ".join(allowed_from)}.',
                    )

                # Validate nội dung khi COMPLETE
                if target == 'COMPLETED':
                    self._validate_completeness(jd)

                now = datetime.now(UTC)
                jd.status = target
                jd.reason = dto.reason
                jd.updated_at = now

                session.add(
                    JdApprovalEventModel(
                        jd_id=jd_id,
                        actor_id=actor_id,
                        action=_STATUS_TO_ACTION[target],
                        reason=dto.reason,
                        created_at=now,
                    )
                )
                await notify_jd(session, jd, actor_id, _STATUS_TO_ACTION[target],
                                reason=dto.reason)

                await session.flush()
                await session.refresh(jd)
                if target in ('COMPLETED', 'APPROVED'):
                    embed_input = build_jd_embed_input(jd)
                response = to_response(jd)

        if embed_input is not None and background_tasks is not None:
            schedule_embedding_jd(
                self.conn,
                embed_input,
                background_tasks=background_tasks,
            )
        return response

    # ------------------------------------------------------------------
    # History
    # ------------------------------------------------------------------

    async def get_history(
        self, jd_id: UUID, page: int, page_size: int
    ) -> dict:
        async with self.conn.async_sessionmaker() as session:
            # Xác nhận JD tồn tại và visible
            await self._get_submitted(session, jd_id)

            total = (
                await session.execute(
                    select(func.count())
                    .select_from(JdApprovalEventModel)
                    .where(JdApprovalEventModel.jd_id == jd_id)
                )
            ).scalar_one()

            rows = (
                await session.execute(
                    select(JdApprovalEventModel, UserModel.fullname)
                    .join(UserModel, UserModel.id == JdApprovalEventModel.actor_id)
                    .where(JdApprovalEventModel.jd_id == jd_id)
                    .order_by(
                        JdApprovalEventModel.created_at.desc(),
                        JdApprovalEventModel.id,
                    )
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            ).all()

        items = []
        for event, actor_name in rows:
            changes = None
            if event.action == 'RECRUITMENT_INFO_UPDATED' and event.reason:
                try:
                    changes = json.loads(event.reason).get('changes')
                except (ValueError, AttributeError):
                    pass
            items.append(
                JdApprovalHistoryItem(
                    id=event.id,
                    jd_id=event.jd_id,
                    actor_id=event.actor_id,
                    actor_name=actor_name,
                    action=event.action,
                    reason=event.reason,
                    changes=changes,
                    created_at=event.created_at,
                )
            )

        return dict(items=items, total=total, page=page, page_size=page_size)

    # ------------------------------------------------------------------
    # Session summaries theo danh sách JD ID
    # ------------------------------------------------------------------

    async def session_summaries(self, jd_ids: list[UUID]) -> list[dict]:
        """Trả tóm tắt phiên tuyển dụng cho từng JD trong danh sách.

        Mỗi JD trả về: tổng số phiên và phiên đại diện (ưu tiên OPEN,
        nếu không có thì lấy phiên mới nhất).
        """
        if not jd_ids:
            return []

        model = RecruitmentSessionModel
        ranked = (
            select(
                model.jd_id,
                model.id,
                model.status,
                model.intake_code,
                model.assigned_hr_id,
                model.application_deadline,
                UserModel.fullname.label('assigned_hr_name'),
                UserModel.email.label('assigned_hr_email'),
                func.count().over(partition_by=model.jd_id).label('total'),
                func.row_number()
                .over(
                    partition_by=model.jd_id,
                    order_by=(
                        case((model.status == 'OPEN', 0), else_=1),
                        model.created_at.desc(),
                        model.id.desc(),
                    ),
                )
                .label('rank'),
            )
            .outerjoin(UserModel, UserModel.id == model.assigned_hr_id)
            .where(model.jd_id.in_(jd_ids))
            .subquery()
        )

        async with self.conn.async_sessionmaker() as session:
            rows = (
                (await session.execute(select(ranked).where(ranked.c.rank == 1)))
                .mappings()
                .all()
            )

        found = {row['jd_id']: row for row in rows}
        return [
            dict(
                jd_id=jd_id,
                total=found[jd_id]['total'] if jd_id in found else 0,
                session=(
                    {
                        key: value
                        for key, value in found[jd_id].items()
                        if key not in ('jd_id', 'total', 'rank')
                    }
                    if jd_id in found
                    else None
                ),
            )
            for jd_id in dict.fromkeys(jd_ids)  # giữ thứ tự, bỏ trùng
        ]

    # ------------------------------------------------------------------
    # Private — validate đủ thông tin để COMPLETE
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_completeness(jd: JobDescriptionModel) -> None:
        """Kiểm tra JD đủ điều kiện để chuyển sang COMPLETED."""
        required = {
            'role': 'vị trí',
            'level': 'cấp bậc',
            'description': 'mô tả công việc',
            'benefits': 'quyền lợi',
            'employment_type': 'loại hình công việc',
            'work_mode': 'hình thức làm việc',
            'contact_email': 'email liên hệ',
            'application_instructions': 'hướng dẫn ứng tuyển',
        }
        missing = [
            label
            for field, label in required.items()
            if not str(getattr(jd, field) or '').strip()
        ]

        # Phải có ít nhất 1 must_have_skill (schema v2)
        if not jd.must_have_skills:
            missing.append('kỹ năng bắt buộc (must_have_skills)')

        # ONSITE / HYBRID bắt buộc có địa điểm
        if jd.work_mode in ('ONSITE', 'HYBRID') and not str(
            jd.work_location or ''
        ).strip():
            missing.append('địa điểm làm việc')

        if missing:
            raise JdDomainError(
                422,
                'Chưa đủ thông tin để hoàn thiện JD: ' + ', '.join(missing) + '.',
            )
