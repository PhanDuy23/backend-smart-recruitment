"""HR Manager routing exceptions and read-only intake history."""

import json
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select
from sqlactive import DBConnection

from modules.email_cv.google_client import GmailOAuthError
from modules.email_cv.models import GmailCvImport, GmailIntakeEvent
from modules.email_cv.storage import S3CvStorage
from modules.recruitment_sessions.models import JobDescriptionModel, RecruitmentSessionModel
from modules.users.infrastructure.persistence.models.orm import UserModel
from modules.users.domain.enums import Role

FINAL = {'ACCEPTED', 'INVALID'}


def serialize(item, title=None, code=None):
    return dict(
        id=item.id,
        sender=item.sender,
        subject=item.subject,
        filename=item.filename,
        recipients=json.loads(item.recipient_addresses),
        cv_id=str(item.cv_id),
        cv_file_id=str(item.cv_file_id),
        recruitment_session_id=str(item.recruitment_session_id)
        if item.recruitment_session_id
        else None,
        position=title,
        intake_code=code,
        intake_status=item.intake_status,
        routing_reason=item.routing_reason,
        imported_at=item.imported_at,
    )


class GmailIntakeService:
    def __init__(self, conn: DBConnection, storage: S3CvStorage):
        self.conn, self.storage = conn, storage

    async def listing(
        self,
        page: int,
        page_size: int,
        status: str | None,
        search: str,
        view: str = 'needs_attention',
    ):
        groups = {
            'needs_attention': ('UNCLASSIFIED', 'UNASSIGNED'),
            'routed': ('PENDING_REVIEW', 'ACCEPTED'),
            'discarded': ('INVALID',),
        }
        if view not in groups:
            raise GmailOAuthError('Nhóm tiếp nhận không hợp lệ.', 422)
        conditions = [GmailCvImport.intake_status.in_(groups[view])]
        if status:
            conditions.append(GmailCvImport.intake_status == status)
        if search:
            # Escape LIKE metacharacters: search is a literal substring.
            pattern = (
                '%'
                + search.replace('!', '!!').replace('%', '!%').replace('_', '!_')
                + '%'
            )
            conditions.append(
                or_(
                    GmailCvImport.filename.ilike(pattern, escape='!'),
                    GmailCvImport.sender.ilike(pattern, escape='!'),
                    GmailCvImport.subject.ilike(pattern, escape='!'),
                )
            )
        async with self.conn.async_sessionmaker() as session:
            total = (
                await session.execute(
                    select(func.count()).select_from(GmailCvImport).where(*conditions)
                )
            ).scalar_one()
            rows = (
                await session.execute(
                    select(
                        GmailCvImport,
                        JobDescriptionModel.role,
                        RecruitmentSessionModel.intake_code,
                    )
                    .outerjoin(
                        RecruitmentSessionModel,
                        GmailCvImport.recruitment_session_id
                        == RecruitmentSessionModel.id,
                    )
                    .outerjoin(
                        JobDescriptionModel,
                        RecruitmentSessionModel.jd_id == JobDescriptionModel.id,
                    )
                    .where(*conditions)
                    .order_by(GmailCvImport.imported_at.desc(), GmailCvImport.id)
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            ).all()
            return dict(
                items=[serialize(*row) for row in rows],
                total=total,
                page=page,
                page_size=page_size,
            )

    async def detail(self, identity: str):
        async with self.conn.async_sessionmaker() as session:
            row = (
                await session.execute(
                    select(
                        GmailCvImport,
                        JobDescriptionModel.role,
                        RecruitmentSessionModel.intake_code,
                    )
                    .outerjoin(
                        RecruitmentSessionModel,
                        GmailCvImport.recruitment_session_id
                        == RecruitmentSessionModel.id,
                    )
                    .outerjoin(
                        JobDescriptionModel,
                        RecruitmentSessionModel.jd_id == JobDescriptionModel.id,
                    )
                    .where(GmailCvImport.id == identity)
                )
            ).first()
            if row is None:
                raise GmailOAuthError('Không tìm thấy CV tiếp nhận.', 404)
            data = serialize(*row)
            events = (
                (
                    await session.execute(
                        select(GmailIntakeEvent)
                        .where(GmailIntakeEvent.import_id == identity)
                        .order_by(GmailIntakeEvent.created_at, GmailIntakeEvent.id)
                    )
                )
                .scalars()
                .all()
            )
            names = (
                dict(
                    (
                        await session.execute(
                            select(UserModel.id, UserModel.fullname).where(
                                UserModel.id.in_({e.actor_id for e in events})
                            )
                        )
                    ).all()
                )
                if events
                else {}
            )
            data['history'] = [
                dict(
                    action=e.action,
                    reason=e.reason,
                    actor_id=str(e.actor_id),
                    actor_name=names.get(e.actor_id, 'HR Manager'),
                    session_id=str(e.session_id) if e.session_id else None,
                    created_at=e.created_at,
                )
                for e in events
            ]
            return data

    async def sessions(self):
        async with self.conn.async_sessionmaker() as session:
            rows = (
                await session.execute(
                    select(
                        RecruitmentSessionModel.id,
                        JobDescriptionModel.role,
                        RecruitmentSessionModel.intake_code,
                        UserModel.email.label('hr_email'),
                    )
                    .join(
                        JobDescriptionModel,
                        JobDescriptionModel.id == RecruitmentSessionModel.jd_id,
                    )
                    .join(
                        UserModel,
                        UserModel.id == RecruitmentSessionModel.assigned_hr_id,
                    )
                    .where(
                        RecruitmentSessionModel.status == 'OPEN',
                        UserModel.role == Role.HR,
                        UserModel.is_active.is_(True),
                        UserModel.deleted_at.is_(None),
                        JobDescriptionModel.status.in_(('APPROVED', 'COMPLETED')),
                        or_(
                            RecruitmentSessionModel.application_deadline.is_(None),
                            RecruitmentSessionModel.application_deadline
                            > datetime.now(UTC),
                        ),
                    )
                    .order_by(JobDescriptionModel.role, RecruitmentSessionModel.id)
                )
            ).all()
            return [
                dict(
                    id=str(r.id),
                    position=r.role,
                    intake_code=r.intake_code,
                    hr_email=r.hr_email,
                )
                for r in rows
            ]

    async def change(
        self,
        identity: str,
        actor_id: UUID,
        action: str,
        reason: str,
        session_id: UUID | None,
    ):
        async with self.conn.async_sessionmaker() as session, session.begin():
            item = (
                await session.execute(
                    select(GmailCvImport)
                    .where(GmailCvImport.id == identity)
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if item is None:
                raise GmailOAuthError('Không tìm thấy CV tiếp nhận.', 404)
            target = {'reject': 'INVALID'}.get(action)
            if item.intake_status in FINAL:
                if target == item.intake_status:
                    return  # Repeated clicks do not duplicate decisions/history.
                raise GmailOAuthError(
                    'CV đã được xử lý; không thể đổi phiên hoặc quyết định.', 409
                )
            if action not in ('assign', 'reject'):
                raise GmailOAuthError(
                    'Tiếp nhận hoặc từ chối nội dung CV được thực hiện bởi HR trong phiên tuyển dụng.',
                    409,
                )
            if item.intake_status not in ('UNCLASSIFIED', 'UNASSIGNED'):
                raise GmailOAuthError(
                    'CV đã chuyển vào phiên. HR phụ trách xử lý hồ sơ tại phiên tuyển dụng.',
                    409,
                )
            if action == 'reject' and not reason.strip():
                raise GmailOAuthError('Nhập lý do loại file.', 422)
            if action == 'assign':
                chosen = session_id
                row = (
                    (
                        await session.execute(
                            select(RecruitmentSessionModel, JobDescriptionModel.status)
                            .join(
                                JobDescriptionModel,
                                JobDescriptionModel.id == RecruitmentSessionModel.jd_id,
                            )
                            .where(RecruitmentSessionModel.id == chosen)
                            .with_for_update(of=RecruitmentSessionModel)
                        )
                    ).first()
                    if chosen
                    else None
                )
                deadline = row[0].application_deadline if row else None
                if deadline and deadline.tzinfo is None:
                    deadline = deadline.replace(tzinfo=UTC)
                if (
                    row is None
                    or row[0].status != 'OPEN'
                    or row[1] not in ('APPROVED', 'COMPLETED')
                    or (deadline and deadline <= datetime.now(UTC))
                ):
                    raise GmailOAuthError(
                        'Chọn phiên tuyển dụng đang mở, JD đã duyệt và còn hạn nhận hồ sơ.',
                        409,
                    )
                if action == 'assign':
                    hr = (
                        await session.get(UserModel, row[0].assigned_hr_id)
                        if row[0].assigned_hr_id
                        else None
                    )
                    if (
                        not hr
                        or hr.role != Role.HR
                        or not hr.is_active
                        or hr.deleted_at
                    ):
                        raise GmailOAuthError(
                            'Phiên chưa có HR phụ trách hợp lệ. Phân công HR trước khi chuyển CV.',
                            409,
                        )
                    item.recruitment_session_id = chosen
                    item.routing_reason = 'MANUAL_ASSIGNMENT'
                    item.intake_status = 'PENDING_REVIEW'
                    from modules.notifications.events import notify_cv_received

                    await notify_cv_received(
                        session,
                        cv_id=item.cv_id,
                        session_id=chosen,
                        import_id=item.id,
                        actor_id=actor_id,
                    )
            if target:
                item.intake_status = target
            session.add(
                GmailIntakeEvent(
                    id=uuid4(),
                    import_id=identity,
                    actor_id=actor_id,
                    action=action,
                    created_at=datetime.now(UTC),
                    reason=reason,
                    session_id=item.recruitment_session_id,
                )
            )

    async def file(self, identity: str):
        async with self.conn.async_sessionmaker() as session:
            item = await session.get(GmailCvImport, identity)
            if item is None:
                raise GmailOAuthError('Không tìm thấy CV tiếp nhận.', 404)
            return await self.storage.read(item.s3_key), item.filename
