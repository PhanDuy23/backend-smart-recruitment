from datetime import UTC, datetime
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from modules.email_cv.candidate_email_dtos import SendCvPassedEmail
from modules.email_cv.candidate_email_service import CandidateEmailService, email_data
from modules.email_cv.draft_dtos import CreateEmailDraft, UpdateEmailDraft
from modules.email_cv.invitation_service import invitation_context, require_sending_hr
from modules.email_cv.models import CandidateEmail
from modules.recruitment_sessions.service import JdError
from modules.users.domain.entities import User


async def locked_email(db: AsyncSession, cv_id: UUID, email_id: UUID) -> CandidateEmail:
    row = (
        await db.execute(
            select(CandidateEmail)
            .where(
                CandidateEmail.id == email_id,
                CandidateEmail.cv_id == cv_id,
                CandidateEmail.kind == 'INTERVIEW_INVITATION',
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if row is None:
        raise JdError(404, 'Không tìm thấy thư của hồ sơ này.')
    return row


class EmailDraftService:
    def __init__(self, mail: CandidateEmailService) -> None:
        self.conn, self.oauth = mail.conn, mail.oauth

    async def detail(
        self, actor: User, cv_id: UUID, email_id: UUID
    ) -> dict[str, object]:
        async with self.conn.async_sessionmaker() as db:
            await invitation_context(db, actor, cv_id)
            row = (
                await db.execute(
                    select(CandidateEmail).where(
                        CandidateEmail.id == email_id, CandidateEmail.cv_id == cv_id
                    )
                )
            ).scalar_one_or_none()
            if row is None:
                raise JdError(404, 'Không tìm thấy thư của hồ sơ này.')
            return email_data(row)

    async def create(
        self, actor: User, cv_id: UUID, dto: CreateEmailDraft
    ) -> dict[str, object]:
        try:
            async with self.conn.async_sessionmaker() as db, db.begin():
                _, rec, _ = await invitation_context(
                    db, actor, cv_id, write=True, sending=False
                )
                require_sending_hr(actor, rec)
                rows = (
                    (
                        await db.execute(
                            select(CandidateEmail).where(
                                or_(
                                    CandidateEmail.idempotency_key
                                    == dto.idempotency_key,
                                    (CandidateEmail.cv_id == cv_id)
                                    & (CandidateEmail.kind == 'INTERVIEW_INVITATION')
                                    & (CandidateEmail.status != 'CANCELLED'),
                                )
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                if rows:
                    for row in rows:
                        if (
                            row.cv_id == cv_id
                            and row.idempotency_key == dto.idempotency_key
                        ):
                            # Retrying creation never overwrites a later edit/send/cancel.
                            return email_data(row)
                    raise JdError(
                        409, 'Đã có thư cho CV này hoặc khóa đã dùng. Kiểm tra lịch sử.'
                    )
                identity, now = uuid4(), datetime.now(UTC)
                mailbox = self.oauth.config.mailbox.strip().lower()
                row = CandidateEmail(
                    id=identity,
                    cv_id=cv_id,
                    import_id=None,
                    session_id=rec.id,
                    kind='INTERVIEW_INVITATION',
                    idempotency_key=dto.idempotency_key,
                    mailbox=mailbox,
                    recipient=str(dto.recipient) if dto.recipient else '',
                    subject=dto.subject,
                    body=dto.body,
                    requested_by=actor.id,
                    status='DRAFT',
                    attempts=0,
                    revision=1,
                    rfc_message_id=f'<candidate-{identity.hex}@{mailbox.split("@")[-1] or "localhost"}>',
                    created_at=now,
                    updated_at=now,
                )
                db.add(row)
                await db.flush()
                return email_data(row)
        except IntegrityError:
            raise JdError(
                409, 'Thư vừa được tạo bởi yêu cầu khác. Tải lại lịch sử.'
            ) from None

    async def edit(
        self, actor: User, cv_id: UUID, email_id: UUID, dto: UpdateEmailDraft
    ) -> dict[str, object]:
        async with self.conn.async_sessionmaker() as db, db.begin():
            _, rec, _ = await invitation_context(
                db, actor, cv_id, write=True, sending=False
            )
            require_sending_hr(actor, rec)
            row = await locked_email(db, cv_id, email_id)
            if row.status != 'DRAFT' or row.revision != dto.expected_revision:
                raise JdError(
                    409, 'Chỉ sửa bản nháp mới nhất. Tải lại thư trước khi sửa.'
                )
            row.recipient = str(dto.recipient) if dto.recipient else ''
            row.subject, row.body = dto.subject, dto.body
            row.revision += 1
            row.requested_by, row.updated_at = actor.id, datetime.now(UTC)
            await db.flush()
            return email_data(row)

    async def delete(
        self, actor: User, cv_id: UUID, email_id: UUID, revision: int
    ) -> dict[str, object]:
        async with self.conn.async_sessionmaker() as db, db.begin():
            await invitation_context(db, actor, cv_id, write=True, sending=False)
            row = await locked_email(db, cv_id, email_id)
            if row.status != 'DRAFT' or row.revision != revision:
                raise JdError(
                    409, 'Chỉ xóa bản nháp mới nhất, không xóa thư đã yêu cầu gửi.'
                )
            await db.delete(row)
            return {'id': email_id, 'deleted': True}

    async def send(
        self, actor: User, cv_id: UUID, email_id: UUID, revision: int
    ) -> dict[str, object]:
        self.oauth.configured()
        async with self.conn.async_sessionmaker() as db, db.begin():
            _, rec, _ = await invitation_context(db, actor, cv_id, write=True)
            row = await locked_email(db, cv_id, email_id)
            if (
                row.status in ('QUEUED', 'SENDING', 'SENT', 'FAILED', 'UNKNOWN')
                and row.revision == revision + 1
            ):
                return email_data(row)
            if row.status != 'DRAFT' or row.revision != revision:
                raise JdError(409, 'Bản nháp đã thay đổi hoặc không còn được gửi.')
            try:
                SendCvPassedEmail(
                    idempotency_key=row.idempotency_key,
                    recipient=row.recipient,
                    subject=row.subject,
                    body=row.body,
                )
            except ValidationError:
                raise JdError(
                    422,
                    'Cần điền email người nhận hợp lệ, tiêu đề và nội dung trước khi gửi.',
                ) from None
            if '{{' in row.subject or '{{' in row.body:
                raise JdError(422, 'Cần điền hết các biến trong thư trước khi gửi.')
            if row.session_id != rec.id:
                raise JdError(409, 'Phiên của CV đã thay đổi. Tạo lại bản nháp.')
            row.mailbox = self.oauth.config.mailbox.strip().lower()
            row.rfc_message_id = (
                f'<candidate-{row.id.hex}@{row.mailbox.split("@")[-1]}>'
            )
            row.status, row.revision = 'QUEUED', row.revision + 1
            row.requested_by, row.updated_at = actor.id, datetime.now(UTC)
            await db.flush()
            return email_data(row)

    async def cancel(
        self, actor: User, cv_id: UUID, email_id: UUID, revision: int
    ) -> dict[str, object]:
        async with self.conn.async_sessionmaker() as db, db.begin():
            await invitation_context(db, actor, cv_id, write=True, sending=False)
            row = await locked_email(db, cv_id, email_id)
            if row.status == 'CANCELLED' and row.revision == revision + 1:
                return email_data(row)
            # The worker claims only QUEUED in its own short transaction. The row
            # lock plus conditional update ensures cancel cannot overwrite SENDING.
            changed = await db.execute(
                update(CandidateEmail)
                .where(
                    CandidateEmail.id == row.id,
                    CandidateEmail.status == 'QUEUED',
                    CandidateEmail.revision == revision,
                )
                .values(
                    status='CANCELLED',
                    revision=revision + 1,
                    updated_at=datetime.now(UTC),
                )
            )
            if changed.rowcount != 1:
                raise JdError(
                    409, 'Thư đã thay đổi hoặc worker đã nhận xử lý, không thể hủy.'
                )
            await db.refresh(row)
            return email_data(row)
