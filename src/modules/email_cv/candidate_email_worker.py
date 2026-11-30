"""Durable outbox: claim once, send outside DB locks, never blindly retry."""

import asyncio
import base64
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from email.policy import SMTP
from email.utils import formataddr, format_datetime

from sqlalchemy import select, update
from modules.email_cv.candidate_email_service import CandidateEmailService
from modules.email_cv.google_client import GmailOAuthError, GmailSendUncertain
from modules.email_cv.models import CandidateEmail
from modules.recruitment_sessions.service import JdError
from modules.users.infrastructure.persistence.models.orm import UserModel
from core.logger import get_app_logger
from modules.notifications.events import notify_email_problem

logger = get_app_logger('candidate_email.worker')


def message_raw(row, sender_name):
    message = EmailMessage(policy=SMTP)
    message['From'] = formataddr((sender_name, row.mailbox))
    message['To'] = row.recipient
    message['Reply-To'] = row.mailbox
    message['Subject'] = row.subject
    message['Message-ID'] = row.rfc_message_id
    message['Date'] = format_datetime(datetime.now(UTC))
    message.set_content(row.body)
    return base64.urlsafe_b64encode(message.as_bytes()).decode()


class CandidateEmailWorker:
    def __init__(self, service: CandidateEmailService):
        self.service = service
        self.conn, self.oauth = service.conn, service.oauth

    async def run(self):
        while True:
            try:
                await self.tick()
            except Exception as error:
                logger.error(
                    'Candidate mail worker failed', error_type=type(error).__name__
                )
            await asyncio.sleep(self.oauth.config.outbound_interval_seconds)

    async def tick(self):
        if not self.oauth.config.outbound_enabled:
            return
        async with self.conn.async_sessionmaker() as db, db.begin():
            # Process termination after send may leave no acknowledgement in DB.
            interrupted = await db.execute(
                update(CandidateEmail)
                .where(
                    CandidateEmail.status == 'SENDING',
                    CandidateEmail.started_at
                    < datetime.now(UTC) - timedelta(minutes=10),
                )
                .values(
                    status='UNKNOWN',
                    last_error='Tiến trình gửi bị gián đoạn. Kiểm tra Sent của Gmail bằng Message-ID; không tự gửi lại.',
                    updated_at=datetime.now(UTC),
                )
                .returning(
                    CandidateEmail.id,
                    CandidateEmail.session_id,
                    CandidateEmail.attempts,
                )
            )
            for email_id, session_id, attempts in interrupted.all():
                await notify_email_problem(
                    db,
                    email_id=email_id,
                    session_id=session_id,
                    attempt=attempts,
                    status='UNKNOWN',
                )
            row = (
                await db.execute(
                    select(CandidateEmail)
                    .where(CandidateEmail.status == 'QUEUED')
                    .order_by(CandidateEmail.created_at, CandidateEmail.id)
                    .limit(1)
                    .with_for_update(skip_locked=True)
                )
            ).scalar_one_or_none()
            if row is None:
                return
            # Conditional claim also protects SQLite test/development execution.
            claimed = await db.execute(
                update(CandidateEmail)
                .where(CandidateEmail.id == row.id, CandidateEmail.status == 'QUEUED')
                .values(
                    status='SENDING',
                    started_at=datetime.now(UTC),
                    updated_at=datetime.now(UTC),
                    attempts=CandidateEmail.attempts + 1,
                )
            )
            if claimed.rowcount != 1:
                return
            identity = row.id
            # Keep a detached, fully loaded snapshot after committing the claim.
            values = {
                key: getattr(row, key)
                for key in (
                    'id',
                    'import_id',
                    'cv_id',
                    'session_id',
                    'mailbox',
                    'recipient',
                    'subject',
                    'body',
                    'rfc_message_id',
                    'requested_by',
                    'attempts',
                )
            }
        from types import SimpleNamespace

        row = SimpleNamespace(**values)
        status, error, response = 'FAILED', None, {}
        try:
            async with self.conn.async_sessionmaker() as db:
                actor = await db.get(UserModel, row.requested_by)
                if not actor or not actor.is_active or actor.deleted_at is not None:
                    raise JdError(409, 'HR yêu cầu gửi đã bị khóa hoặc xóa.')
                if row.cv_id is not None:
                    from modules.email_cv.invitation_service import invitation_context

                    _, rec, _ = await invitation_context(
                        db, actor, row.cv_id, write=True
                    )
                    passed = True
                else:
                    item, rec = await self.service.context(
                        db, actor, row.import_id, write=True
                    )
                    passed = item.screening_result == 'PASSED'
                if rec.id != row.session_id or not passed:
                    raise JdError(
                        409,
                        'Phiên hoặc kết quả sàng lọc đã thay đổi; cần HR kiểm tra lại.',
                    )
            if row.mailbox != self.oauth.config.mailbox.strip().lower():
                raise JdError(
                    409, 'Hộp thư hệ thống đã thay đổi; không gửi bằng tài khoản khác.'
                )
            token = await self.oauth.access_token()
            raw = message_raw(row, self.oauth.config.sender_name)
            # Only explicit HR queue requests reach this call; no auto-send on pass.
            response = await self.oauth.google.send(token, raw)
            status = 'SENT'
        except GmailSendUncertain as failure:
            status, error = 'UNKNOWN', failure.detail
        except (GmailOAuthError, JdError) as failure:
            error = str(failure)
        except Exception as failure:
            # Any unexpected exception might happen after provider acceptance.
            status, error = (
                'UNKNOWN',
                'Không xác định kết quả gửi. Kiểm tra Gmail Sent trước khi xử lý tiếp.',
            )
            logger.error(
                'Candidate email outcome unknown',
                email_id=str(identity),
                error_type=type(failure).__name__,
            )
        async with self.conn.async_sessionmaker() as db, db.begin():
            saved = await db.execute(
                update(CandidateEmail)
                .where(
                    CandidateEmail.id == identity, CandidateEmail.status == 'SENDING'
                )
                .values(
                    status=status,
                    last_error=error,
                    gmail_message_id=response.get('id'),
                    gmail_thread_id=response.get('threadId'),
                    sent_at=datetime.now(UTC) if status == 'SENT' else None,
                    updated_at=datetime.now(UTC),
                )
            )
            if saved.rowcount == 1 and status in ('FAILED', 'UNKNOWN'):
                await notify_email_problem(
                    db,
                    email_id=identity,
                    session_id=row.session_id,
                    attempt=row.attempts,
                    status=status,
                )
