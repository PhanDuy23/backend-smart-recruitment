"""HR Manager completion of JDs submitted by Hiring Managers."""

import json
from datetime import UTC, datetime
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import case, func, or_, select

from modules.jobs.dtos import JdResponse, RecruitmentInfoUpdate
from modules.jobs.models import (
    JdApprovalEventModel,
    JobDescriptionModel,
    RecruitmentSessionModel,
)
from modules.jobs.service import JdError, JdService
from modules.notifications.events import notify_jd
from modules.users.infrastructure.persistence.models.orm import UserModel

VISIBLE = (
    'PENDING_COMPLETION',
    'COMPLETED',
    'APPROVED',
    'REJECTED',
    'REQUESTED_CHANGES',
)

class HrManagerJdService(JdService):
    async def session_summaries(self, jd_ids: list[UUID]) -> list[dict[str, object]]:
        if not jd_ids:
            return []
        # One query for the visible JD page, independent of session history size.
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
                    jd_id=identity,
                    total=found[identity]['total'] if identity in found else 0,
                    session={
                        key: value
                        for key, value in found[identity].items()
                        if key not in ('jd_id', 'total', 'rank')
                    }
                    if identity in found
                    else None,
                )
                for identity in dict.fromkeys(jd_ids)
            ]

    async def submitted(self, session, identity: UUID, lock=False):
        query = select(JobDescriptionModel).where(
            JobDescriptionModel.id == identity, JobDescriptionModel.status.in_(VISIBLE)
        )
        if lock and session.bind.dialect.name != 'sqlite':
            query = query.with_for_update()
        jd = (await session.execute(query)).scalar_one_or_none()
        if jd is None:
            raise JdError(404, 'Không tìm thấy JD đã được HM gửi.')
        return jd

    async def manager_list(
        self, page: int, page_size: int, status: str | None, search: str
    ):
        conditions = [JobDescriptionModel.status.in_(VISIBLE)]
        if status:
            if status == 'COMPLETED':
                conditions.append(
                    JobDescriptionModel.status.in_(('COMPLETED', 'APPROVED'))
                )
            else:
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
            items = (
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
                items=[JdResponse.model_validate(jd) for jd in items],
                total=total,
                page=page,
                page_size=page_size,
            )

    async def manager_detail(self, identity: UUID):
        async with self.conn.async_sessionmaker() as session:
            return JdResponse.model_validate(await self.submitted(session, identity))

    async def recruitment_update(
        self, actor: UUID, identity: UUID, dto: RecruitmentInfoUpdate
    ):
        async with self.conn.async_sessionmaker() as session, session.begin():
            jd = await self.submitted(session, identity, lock=True)
            if jd.status != 'PENDING_COMPLETION':
                raise JdError(
                    409, 'JD đã hoàn thiện, không thể chỉnh sửa thông tin tuyển dụng.'
                )
            changes = {}
            for key, value in dto.model_dump(mode='json', exclude_unset=True).items():
                old = getattr(jd, key)
                if old != value:
                    changes[key] = {'before': old, 'after': value}
                    setattr(jd, key, value)
            if changes:
                now = datetime.now(UTC)
                jd.updated_at = now
                session.add(
                    JdApprovalEventModel(
                        jd_id=identity,
                        actor_id=actor,
                        action='RECRUITMENT_INFO_UPDATED',
                        reason=json.dumps({'changes': changes}, ensure_ascii=False),
                        created_at=now,
                    )
                )
                await session.flush()
                await session.refresh(jd)
            return JdResponse.model_validate(jd)

    async def complete(self, actor: UUID, identity: UUID) -> JdResponse:
        async with self.conn.async_sessionmaker() as session, session.begin():
            jd = await self.submitted(session, identity, lock=True)
            if jd.status == 'COMPLETED':
                return JdResponse.model_validate(jd)
            else:
                required = {
                    'role': 'vị trí',
                    'level': 'cấp bậc',
                    'description': 'mô tả công việc',
                    'required_experience': 'yêu cầu kinh nghiệm',
                    'benefits': 'quyền lợi',
                    'employment_type': 'loại hình công việc',
                    'work_mode': 'hình thức làm việc',
                    'contact_email': 'email liên hệ',
                    'application_instructions': 'hướng dẫn ứng tuyển',
                }
                missing = [
                    label
                    for key, label in required.items()
                    if not (getattr(jd, key) or '').strip()
                ]
                if not jd.skills or any(
                    not isinstance(skill, str) or not skill.strip()
                    for skill in jd.skills
                ):
                    missing.append('kỹ năng')
                if (
                    jd.work_mode in ('ONSITE', 'HYBRID')
                    and not (jd.work_location or '').strip()
                ):
                    missing.append('địa điểm làm việc')
                if missing:
                    raise JdError(
                        422,
                        'Chưa đủ thông tin để hoàn thiện: ' + ', '.join(missing) + '.',
                    )
                try:
                    RecruitmentInfoUpdate(
                        **{
                            key: getattr(jd, key)
                            for key in RecruitmentInfoUpdate.model_fields
                        }
                    )
                except ValidationError:
                    raise JdError(
                        422,
                        'Thông tin tuyển dụng không hợp lệ. Kiểm tra email, điện thoại và hình thức làm việc.',
                    ) from None
                now = datetime.now(UTC)
                jd.status = 'COMPLETED'
                await notify_jd(session, jd, actor, 'COMPLETED')
                jd.updated_at = now
                session.add(
                    JdApprovalEventModel(
                        jd_id=identity,
                        actor_id=actor,
                        action='COMPLETED',
                        reason='HR Manager xác nhận hoàn thiện nội dung JD.',
                        created_at=now,
                    )
                )
                await session.flush()
                await session.refresh(jd)
                return JdResponse.model_validate(jd)

    async def approve(
        self, actor: UUID, identity: UUID, reason: str | None = None
    ) -> JdResponse:
        async with self.conn.async_sessionmaker() as session, session.begin():
            jd = await self.submitted(session, identity, lock=True)
            if jd.status == 'APPROVED':
                return JdResponse.model_validate(jd)
            if jd.status != 'COMPLETED':
                raise JdError(
                    409,
                    f'Chỉ được phê duyệt JD đã hoàn thiện (COMPLETED). Trạng thái hiện tại: {jd.status}.',
                )
            now = datetime.now(UTC)
            jd.status = 'APPROVED'
            await notify_jd(session, jd, actor, 'APPROVED', reason=reason)
            jd.updated_at = now
            session.add(
                JdApprovalEventModel(
                    jd_id=identity,
                    actor_id=actor,
                    action='APPROVED',
                    reason=reason or 'HR Manager phê duyệt JD.',
                    created_at=now,
                )
            )
            await session.flush()
            await session.refresh(jd)
            return JdResponse.model_validate(jd)

    async def reject(self, actor: UUID, identity: UUID, reason: str) -> JdResponse:
        async with self.conn.async_sessionmaker() as session, session.begin():
            jd = await self.submitted(session, identity, lock=True)
            if jd.status not in ('PENDING_COMPLETION', 'COMPLETED'):
                raise JdError(
                    409,
                    f'Chỉ được từ chối JD đang chờ bổ sung hoặc đã hoàn thiện. Trạng thái hiện tại: {jd.status}.',
                )
            clean_reason = reason.strip()
            if not clean_reason:
                raise JdError(422, 'Lý do từ chối không được để trống.')
            now = datetime.now(UTC)
            jd.status = 'REJECTED'
            await notify_jd(session, jd, actor, 'REJECTED', reason=clean_reason)
            jd.updated_at = now
            session.add(
                JdApprovalEventModel(
                    jd_id=identity,
                    actor_id=actor,
                    action='REJECTED',
                    reason=clean_reason,
                    created_at=now,
                )
            )
            await session.flush()
            await session.refresh(jd)
            return JdResponse.model_validate(jd)

    async def request_changes(
        self, actor: UUID, identity: UUID, reason: str
    ) -> JdResponse:
        async with self.conn.async_sessionmaker() as session, session.begin():
            jd = await self.submitted(session, identity, lock=True)
            if jd.status not in ('PENDING_COMPLETION', 'COMPLETED'):
                raise JdError(
                    409,
                    f'Chỉ được yêu cầu chỉnh sửa JD đang chờ bổ sung hoặc đã hoàn thiện. Trạng thái hiện tại: {jd.status}.',
                )
            clean_reason = reason.strip()
            if not clean_reason:
                raise JdError(422, 'Nội dung yêu cầu chỉnh sửa không được để trống.')
            now = datetime.now(UTC)
            jd.status = 'REQUESTED_CHANGES'
            await notify_jd(session, jd, actor, 'REQUESTED_CHANGES', reason=clean_reason)
            jd.updated_at = now
            session.add(
                JdApprovalEventModel(
                    jd_id=identity,
                    actor_id=actor,
                    action='REQUESTED_CHANGES',
                    reason=clean_reason,
                    created_at=now,
                )
            )
            await session.flush()
            await session.refresh(jd)
            return JdResponse.model_validate(jd)

    async def history(self, identity: UUID, page: int, page_size: int):
        async with self.conn.async_sessionmaker() as session:
            await self.submitted(session, identity)
            total = (
                await session.execute(
                    select(func.count())
                    .select_from(JdApprovalEventModel)
                    .where(JdApprovalEventModel.jd_id == identity)
                )
            ).scalar_one()
            events = (
                await session.execute(
                    select(JdApprovalEventModel, UserModel.fullname)
                    .join(UserModel, UserModel.id == JdApprovalEventModel.actor_id)
                    .where(JdApprovalEventModel.jd_id == identity)
                    .order_by(
                        JdApprovalEventModel.created_at.desc(), JdApprovalEventModel.id
                    )
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            ).all()
            items = []
            for event, name in events:
                changes = None
                if event.action == 'RECRUITMENT_INFO_UPDATED' and event.reason:
                    try:
                        changes = json.loads(event.reason).get('changes')
                    except (ValueError, AttributeError):
                        pass
                items.append(
                    dict(
                        id=event.id,
                        jd_id=event.jd_id,
                        actor_id=event.actor_id,
                        actor_name=name,
                        action=event.action,
                        reason=event.reason,
                        changes=changes,
                        created_at=event.created_at,
                    )
                )
            return dict(items=items, total=total, page=page, page_size=page_size)
