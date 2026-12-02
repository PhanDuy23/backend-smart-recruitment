"""Link manual uploads to recruitment sessions like Gmail intake."""

from datetime import UTC, datetime
from uuid import UUID

from sqlactive import DBConnection

from modules.email_cv.models import GmailCvImport
from modules.email_cv.service import digest
from modules.notifications.events import notify_cv_received


async def record_manual_cv_import(
    conn: DBConnection,
    *,
    cv_id: UUID,
    cv_file_id: UUID,
    filename: str,
    s3_key: str,
    recruitment_session_id: UUID,
    actor_id: UUID | None = None,
) -> None:
    import_id = digest(f'manual\n{cv_id}\n{cv_file_id}')
    async with conn.async_sessionmaker() as session, session.begin():
        session.add(
            GmailCvImport(
                id=import_id,
                mailbox='manual',
                message_id=str(cv_id),
                part_id=str(cv_file_id),
                sender='manual-upload',
                subject='',
                filename=filename[:500],
                s3_key=s3_key,
                cv_id=cv_id,
                cv_file_id=cv_file_id,
                recruitment_session_id=recruitment_session_id,
                recipient_addresses='[]',
                # A manual upload is intentionally submitted by the uploader;
                # it must not wait in the Gmail intake review queue.
                intake_status='ACCEPTED',
                routing_reason='MANUAL_UPLOAD',
                imported_at=datetime.now(UTC),
            )
        )
        await notify_cv_received(
            session,
            cv_id=cv_id,
            session_id=recruitment_session_id,
            import_id=import_id,
            actor_id=actor_id,
        )
