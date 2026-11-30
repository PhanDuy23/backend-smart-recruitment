"""HR-confirmed screening and durable outgoing mail requests (no send in HTTP)."""

import json
from datetime import UTC, datetime
from email.utils import getaddresses
from pathlib import PurePosixPath
from uuid import uuid4

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import or_, select, func
from sqlalchemy.exc import IntegrityError
from sqlactive import DBConnection

from modules.email_cv.candidate_email_dtos import ScreeningDecision, SendCvPassedEmail
from modules.email_cv.models import CandidateEmail, GmailCvImport, GmailIntakeEvent
from modules.email_cv.service import GmailOAuthService
from modules.recruitment_sessions.models import RecruitmentSessionModel, JobDescriptionModel
from modules.recruitment_sessions.service import JdError
from modules.users.domain.enums import Role

EMAIL = TypeAdapter(EmailStr)


def email_data(row):
    return {
        key: getattr(row, key)
        for key in (
            'id',
            'import_id',
            'cv_id',
            'session_id',
            'kind',
            'idempotency_key',
            'mailbox',
            'recipient',
            'subject',
            'body',
            'requested_by',
            'status',
            'attempts',
            'revision',
            'gmail_message_id',
            'rfc_message_id',
            'gmail_thread_id',
            'last_error',
            'created_at',
            'updated_at',
            'started_at',
            'sent_at',
        )
    }


def screening_data(item):
    return dict(
        import_id=item.id,
        result=item.screening_result,
        note=item.screening_note,
        screened_by=item.screened_by,
        screened_at=item.screened_at,
    )


class CandidateEmailService:
    def __init__(self, conn: DBConnection, oauth: GmailOAuthService):
        self.conn, self.oauth = conn, oauth

    async def context(self, db, actor, identity, write=False):
        item = await db.get(GmailCvImport, identity)
        if item is None or item.recruitment_session_id is None:
            raise JdError(404, 'Không tìm thấy hồ sơ trong phiên tuyển dụng.')
        rec = (
            (
                await db.execute(
                    select(RecruitmentSessionModel)
                    .where(RecruitmentSessionModel.id == item.recruitment_session_id)
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if write
            else await db.get(RecruitmentSessionModel, item.recruitment_session_id)
        )
        if rec is None or actor.role not in (Role.HR, Role.HR_MANAGER):
            raise JdError(404, 'Không tìm thấy hồ sơ được phép xử lý.')
        if actor.role == Role.HR and rec.assigned_hr_id != actor.id:
            raise JdError(404, 'Không tìm thấy hồ sơ được phân công.')
        if write:
            if actor.role != Role.HR or rec.assigned_hr_id != actor.id:
                raise JdError(
                    403, 'Chỉ HR phụ trách phiên được sàng lọc và gửi thông báo.'
                )
            if rec.status != 'OPEN':
                raise JdError(409, 'Phiên đã đóng, không được gửi thông báo mới.')
            item = (
                await db.execute(
                    select(GmailCvImport)
                    .where(GmailCvImport.id == identity)
                    .with_for_update()
                    .execution_options(populate_existing=True)
                )
            ).scalar_one()
            if (
                item.recruitment_session_id != rec.id
                or item.intake_status != 'ACCEPTED'
            ):
                raise JdError(
                    409, 'Cần tiếp nhận CV hợp lệ trong phiên trước khi sàng lọc.'
                )
            from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
            from modules.cv.infrastructure.persistence.models.tables.candidate import (
                CandidateModel,
            )

            valid_cv = (
                await db.execute(
                    select(CvModel.id)
                    .join(CandidateModel, CandidateModel.id == CvModel.candidate_id)
                    .where(
                        CvModel.id == item.cv_id,
                        CvModel.deleted_at.is_(None),
                        CandidateModel.deleted_at.is_(None),
                    )
                )
            ).scalar_one_or_none()
            if valid_cv is None:
                raise JdError(409, 'CV hoặc ứng viên đã bị xóa; không gửi thông báo.')
        return item, rec

    async def result(self, actor, identity):
        async with self.conn.async_sessionmaker() as db:
            item, _ = await self.context(db, actor, identity)
            return screening_data(item)

    async def decide(self, actor, identity, dto: ScreeningDecision):
        async with self.conn.async_sessionmaker() as db, db.begin():
            item, rec = await self.context(db, actor, identity, write=True)
            existing = (
                (
                    await db.execute(
                        select(CandidateEmail).where(
                            CandidateEmail.import_id == identity
                        )
                    )
                )
                .scalars()
                .all()
            )
            if dto.result != 'PASSED' and any(
                e.status in ('QUEUED', 'SENDING', 'SENT', 'UNKNOWN') for e in existing
            ):
                raise JdError(
                    409,
                    'Đã yêu cầu hoặc gửi thông báo đạt CV; không được đổi ngược kết quả.',
                )
            if item.screening_result != dto.result or item.screening_note != dto.note:
                result_changed = item.screening_result != dto.result
                before = screening_data(item)
                item.screening_result, item.screening_note = dto.result, dto.note
                item.screened_by, item.screened_at = actor.id, datetime.now(UTC)
                if result_changed:
                    from modules.notifications.events import notify_session

                    await notify_session(
                        db,
                        rec,
                        actor.id,
                        'CV_SCREENING_RESULT_CHANGED',
                        'Kết quả sàng lọc CV đã cập nhật',
                        recipients=(rec.hiring_manager_id,),
                    )
                db.add(
                    GmailIntakeEvent(
                        id=uuid4(),
                        import_id=item.id,
                        actor_id=actor.id,
                        action='screening_' + dto.result.lower(),
                        session_id=rec.id,
                        reason=json.dumps(
                            {'before': before, 'after': screening_data(item)},
                            default=str,
                            ensure_ascii=False,
                        ),
                        created_at=datetime.now(UTC),
                    )
                )
            return screening_data(item)

    async def preview(self, actor, identity):
        from modules.cv.infrastructure.persistence.models.tables.candidate import (
            CandidateModel,
        )
        from modules.cv.infrastructure.persistence.models.tables.cv import CvModel

        async with self.conn.async_sessionmaker() as db:
            item, rec = await self.context(db, actor, identity, write=True)
            if item.screening_result != 'PASSED':
                raise JdError(409, 'Đánh dấu đạt vòng CV trước khi soạn thông báo.')
            jd = await db.get(JobDescriptionModel, rec.jd_id)
            person = (
                await db.execute(
                    select(CandidateModel.full_name, CandidateModel.email)
                    .join(CvModel, CvModel.candidate_id == CandidateModel.id)
                    .where(
                        CvModel.id == item.cv_id,
                        CvModel.deleted_at.is_(None),
                        CandidateModel.deleted_at.is_(None),
                    )
                )
            ).first()
            recipient, source = None, None
            addresses = getaddresses([item.sender])
            sender = addresses[0][1] if len(addresses) == 1 else ''
            for value, label in (
                (person.email if person else '', 'CV'),
                (sender, 'EMAIL_SENDER'),
            ):
                try:
                    recipient = EMAIL.validate_python(value)
                    source = label
                    break
                except ValidationError:
                    continue
            name = (
                person.full_name
                if person and person.full_name != PurePosixPath(item.filename).stem
                else None
            )
            position = jd.role if jd else 'vị trí đã ứng tuyển'
            mailbox = self.oauth.config.mailbox.strip().lower()
            subject = f'Thông báo kết quả vòng hồ sơ — {position}'[:200]
            body = (
                (f'Chào {name},' if name else 'Chào anh/chị,')
                + f'\n\nCảm ơn anh/chị đã ứng tuyển vị trí {position}. Sau khi xem xét hồ sơ, chúng tôi trân trọng thông báo anh/chị đã vượt qua vòng sàng lọc CV.\n\nChúng tôi mong muốn trao đổi thêm trong buổi phỏng vấn. Vui lòng phản hồi email này với 2–3 khung giờ thuận tiện để bộ phận tuyển dụng sắp xếp và gửi lịch xác nhận.\n\nThông báo này chưa xác nhận lịch phỏng vấn và không phải thư mời nhận việc.\n\nTrân trọng,\n{actor.fullname}\n{self.oauth.config.sender_name}\nEmail liên hệ: {mailbox}'
            )
            return dict(
                import_id=identity,
                session_id=rec.id,
                recipient=recipient,
                recipient_source=source,
                subject=subject,
                body=body,
                from_email=mailbox,
                reply_to=mailbox,
                warning='HR cần kiểm tra và xác nhận người nhận, nội dung trước khi gửi.',
            )

    async def enqueue(self, actor, identity, dto: SendCvPassedEmail):
        self.oauth.configured()
        try:
            async with self.conn.async_sessionmaker() as db, db.begin():
                item, rec = await self.context(db, actor, identity, write=True)
                if item.screening_result != 'PASSED':
                    raise JdError(409, 'Chỉ gửi thông báo cho hồ sơ đạt vòng CV.')
                existing = (
                    (
                        await db.execute(
                            select(CandidateEmail).where(
                                or_(
                                    CandidateEmail.idempotency_key
                                    == dto.idempotency_key,
                                    (CandidateEmail.import_id == identity)
                                    & (CandidateEmail.kind == 'CV_PASSED'),
                                )
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                if existing:
                    row = existing[0]
                    if (
                        row.import_id == identity
                        and row.idempotency_key == dto.idempotency_key
                        and (row.recipient, row.subject, row.body)
                        == (str(dto.recipient), dto.subject, dto.body)
                    ):
                        return email_data(row)
                    raise JdError(
                        409,
                        'Đã có yêu cầu thông báo hoặc khóa gửi đã dùng. Xem lịch sử; chỉ thử lại thư FAILED.',
                    )
                now, identity_mail = datetime.now(UTC), uuid4()
                mailbox = self.oauth.config.mailbox.strip().lower()
                row = CandidateEmail(
                    id=identity_mail,
                    import_id=identity,
                    session_id=rec.id,
                    kind='CV_PASSED',
                    idempotency_key=dto.idempotency_key,
                    mailbox=mailbox,
                    recipient=str(dto.recipient),
                    subject=dto.subject,
                    body=dto.body,
                    requested_by=actor.id,
                    status='QUEUED',
                    attempts=0,
                    rfc_message_id=f'<candidate-{identity_mail.hex}@{mailbox.split("@")[-1]}>',
                    created_at=now,
                    updated_at=now,
                )
                db.add(row)
                await db.flush()
                return email_data(row)
        except IntegrityError:
            raise JdError(
                409, 'Yêu cầu gửi trùng. Tải lại lịch sử trước khi thao tác tiếp.'
            ) from None

    async def history(self, actor, identity, page=1, page_size=20):
        async with self.conn.async_sessionmaker() as db:
            await self.context(db, actor, identity)
            count = (
                await db.execute(
                    select(func.count())
                    .select_from(CandidateEmail)
                    .where(CandidateEmail.import_id == identity)
                )
            ).scalar_one()
            rows = (
                (
                    await db.execute(
                        select(CandidateEmail)
                        .where(CandidateEmail.import_id == identity)
                        .order_by(CandidateEmail.created_at.desc(), CandidateEmail.id)
                        .offset((page - 1) * page_size)
                        .limit(page_size)
                    )
                )
                .scalars()
                .all()
            )
            return dict(
                items=[email_data(row) for row in rows],
                total=count,
                page=page,
                page_size=page_size,
            )

    async def retry(self, actor, identity, email_id):
        async with self.conn.async_sessionmaker() as db, db.begin():
            item, _ = await self.context(db, actor, identity, write=True)
            if item.screening_result != 'PASSED':
                raise JdError(409, 'Hồ sơ không còn đạt vòng CV.')
            row = (
                await db.execute(
                    select(CandidateEmail)
                    .where(
                        CandidateEmail.id == email_id,
                        CandidateEmail.import_id == identity,
                    )
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if row is None:
                raise JdError(404, 'Không tìm thấy email của hồ sơ này.')
            if row.status == 'QUEUED':
                return email_data(row)
            if row.status != 'FAILED':
                raise JdError(
                    409,
                    'Chỉ thử lại thư FAILED. Thư SENT/UNKNOWN không gửi lại để tránh trùng.',
                )
            row.status, row.last_error = 'QUEUED', None
            row.requested_by, row.updated_at = actor.id, datetime.now(UTC)
            return email_data(row)
