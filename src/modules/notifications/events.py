"""Adapters for existing transactional workflows (no separate commits)."""

from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from modules.cv.domain.enums import CvProcessingStatus as Status
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.cv.infrastructure.persistence.models.tables.cv_file import CvFileModel
from modules.notifications.publisher import NotificationPublisher, event_key
from modules.recruitment_sessions.models import (
    JobDescriptionModel,
    RecruitmentSessionModel,
)
from shared.application.interfaces.notification_publisher import NotificationEvent

publisher = NotificationPublisher()


async def notify_jd(
    session: AsyncSession,
    jd: JobDescriptionModel,
    actor_id: UUID,
    action: str,
    *,
    reason: str | None = None,
) -> None:
    titles = {
        'SUBMITTED': 'JD mới cần xử lý',
        'COMPLETED': 'JD đã được hoàn thiện',
        'APPROVED': 'JD đã được phê duyệt',
        'REJECTED': 'JD bị từ chối',
        'REQUESTED_CHANGES': 'JD cần chỉnh sửa',
    }
    await publisher.publish(
        session,
        NotificationEvent(
            event_id=uuid4(),
            event_type='JD_' + action,
            title=titles[action],
            message=f'{titles[action]}: {jd.role}.',
            resource_type='jd',
            resource_id=jd.id,
            actor_id=actor_id,
            recipient_ids=() if action == 'SUBMITTED' else (jd.created_by,),
            recipient_roles=('hr_manager',) if action == 'SUBMITTED' else (),
            # Reasons remain in authorized JD history; avoid disclosing free text.
            metadata={'status': jd.status, 'has_reason': bool(reason)},
        ),
    )


async def notify_session(
    session: AsyncSession,
    rec: RecruitmentSessionModel,
    actor_id: UUID | None,
    event_type: str,
    title: str,
    *,
    recipients: tuple[UUID | None, ...] | None = None,
) -> None:
    recipients = (
        recipients
        if recipients is not None
        else (rec.assigned_hr_id, rec.hiring_manager_id)
    )
    await publisher.publish(
        session,
        NotificationEvent(
            event_id=uuid4(),
            event_type=event_type,
            title=title,
            message=f'{title}: {rec.intake_code or rec.id}.',
            resource_type='recruitment_session',
            resource_id=rec.id,
            actor_id=actor_id,
            recipient_ids=tuple(r for r in recipients if r),
            metadata={'session_id': str(rec.id)},
        ),
    )


async def notify_cv_received(
    session: AsyncSession,
    *,
    cv_id: UUID,
    session_id: UUID,
    import_id: str,
    actor_id: UUID | None = None,
) -> None:
    rec = await session.get(RecruitmentSessionModel, session_id)
    if rec is None:
        return
    await publisher.publish(
        session,
        NotificationEvent(
            event_id=event_key(f'cv-received:{import_id}:{session_id}'),
            event_type='CV_RECEIVED',
            title='Có CV mới cần kiểm tra',
            message=f'Phiên {rec.intake_code or rec.id} có hồ sơ mới cần kiểm tra.',
            # New intake may not yet be visible in CV Hub. Open the session instead.
            resource_type='recruitment_session',
            resource_id=rec.id,
            actor_id=actor_id,
            recipient_ids=(rec.assigned_hr_id,) if rec.assigned_hr_id else (),
            recipient_roles=() if rec.assigned_hr_id else ('hr_manager',),
            metadata={
                'cv_id': str(cv_id),
                'session_id': str(rec.id),
                'import_id': import_id,
            },
        ),
    )


async def notify_cv_change(
    session: AsyncSession,
    cv: CvModel,
    actor_id: UUID | None,
    event_type: str,
    title: str,
    *,
    event_id: UUID | None = None,
    metadata: dict | None = None,
) -> None:
    rec = await session.get(RecruitmentSessionModel, cv.recruitment_session_id)
    if rec is None:
        return
    extraction = event_type.startswith('CV_EXTRACTION_')
    recipients = (
        (rec.assigned_hr_id,)
        if extraction
        else (rec.assigned_hr_id, rec.hiring_manager_id)
    )
    await publisher.publish(
        session,
        NotificationEvent(
            event_id=event_id or uuid4(),
            event_type=event_type,
            title=title,
            message=f'{title} trong phiên {rec.intake_code or rec.id}.',
            resource_type='cv',
            resource_id=cv.id,
            actor_id=actor_id,
            recipient_ids=tuple(r for r in recipients if r),
            recipient_roles=('hr_manager',)
            if extraction and not rec.assigned_hr_id
            else (),
            metadata={'session_id': str(rec.id), **(metadata or {})},
        ),
    )


async def notify_extraction(
    session: AsyncSession, file: CvFileModel, previous_status: Status
) -> None:
    if file.processing_status == previous_status or file.processing_status not in (
        Status.FAILED,
        Status.REVIEW_REQUIRED,
    ):
        return
    cv = await session.get(CvModel, file.cv_id)
    if cv is None:
        return
    needs_review = file.processing_status == Status.REVIEW_REQUIRED
    # Worker claim is persisted per attempt; legacy uploads are serialized by row lock.
    report = file.extraction_report or {}
    claim = report.get('claim_id')
    event_id = (
        event_key(f'extract:{file.id}:{claim}:{file.processing_status}')
        if claim
        else uuid4()
    )
    await notify_cv_change(
        session,
        cv,
        None,
        'CV_EXTRACTION_REVIEW_REQUIRED' if needs_review else 'CV_EXTRACTION_FAILED',
        'CV cần kiểm tra nội dung OCR' if needs_review else 'Trích xuất CV thất bại',
        event_id=event_id,
        metadata={'cv_file_id': str(file.id)},
    )


async def notify_availability(
    session: AsyncSession,
    *,
    session_ids: set[UUID],
    actor_id: UUID,
    action: str,
    schedule_id: UUID,
) -> None:
    for session_id in session_ids:
        rec = await session.get(RecruitmentSessionModel, session_id)
        if rec is None or rec.status != 'OPEN':
            continue
        await publisher.publish(
            session,
            NotificationEvent(
                event_id=uuid4(),
                event_type='AVAILABILITY_' + action,
                title='Lịch rảnh của người tham gia đã thay đổi',
                message=f'Kiểm tra lịch rảnh để sắp xếp phỏng vấn cho phiên {rec.intake_code or rec.id}.',
                resource_type='recruitment_session',
                resource_id=rec.id,
                actor_id=actor_id,
                recipient_ids=tuple(
                    r for r in (rec.assigned_hr_id, rec.hiring_manager_id) if r
                ),
                metadata={'schedule_id': str(schedule_id), 'session_id': str(rec.id)},
            ),
        )


async def notify_email_problem(
    session: AsyncSession,
    *,
    email_id: UUID,
    session_id: UUID,
    attempt: int,
    status: str,
) -> None:
    rec = await session.get(RecruitmentSessionModel, session_id)
    if rec is None:
        return
    await publisher.publish(
        session,
        NotificationEvent(
            event_id=event_key(f'email:{email_id}:{attempt}:{status}'),
            event_type='CANDIDATE_EMAIL_' + status,
            title='Email ứng viên cần kiểm tra',
            message='Gửi email thất bại hoặc chưa xác định kết quả. Kiểm tra lịch sử trước khi thử lại.',
            resource_type='recruitment_session',
            resource_id=rec.id,
            recipient_ids=(rec.assigned_hr_id,) if rec.assigned_hr_id else (),
            recipient_roles=() if rec.assigned_hr_id else ('hr_manager',),
            metadata={
                'email_id': str(email_id),
                'session_id': str(rec.id),
                'status': status,
            },
        ),
    )
