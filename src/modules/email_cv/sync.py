import asyncio
import base64
import binascii
import io
import json
import zipfile
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import PurePosixPath
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import insert, text

from core.config import settings
from core.logger import get_app_logger
from modules.cv.domain.constants import (
    ALLOWED_EMAIL_CV_EXTENSIONS as ALLOWED_CV_EXTENSIONS,
)
from modules.cv.domain.enums import CvFileType, CvProcessingStatus, CvStatus
from modules.cv.infrastructure.persistence.models import (
    CandidateModel,
    CvFileModel,
    CvModel,
)
from modules.email_cv.google_client import GmailOAuthError
from modules.email_cv.models import GmailCvImport
from modules.email_cv.routing import routing_hint, resolve_route
from modules.email_cv.service import GmailOAuthService, digest
from modules.email_cv.storage import S3CvStorage

logger = get_app_logger('email_cv.sync')


def parts(payload: dict, path: str = '0'):
    """Walk nested multipart messages; path is stable even if partId is absent."""
    if payload.get('filename'):
        yield path, payload
    for index, child in enumerate(payload.get('parts', [])):
        yield from parts(child, f'{path}.{index}')


class GmailCvSyncService:
    def __init__(self, oauth: GmailOAuthService, storage: S3CvStorage) -> None:
        self.oauth = oauth
        self.storage = storage
        self.lock = asyncio.Lock()

    @asynccontextmanager
    async def exclusive(self):
        if self.lock.locked():
            yield False
            return
        async with self.lock:
            engine = self.oauth.conn.async_engine
            if engine.dialect.name != 'postgresql':
                yield True
                return
            # Transaction-scoped lock is released even on cancellation/process exit.
            async with engine.begin() as connection:
                acquired = (
                    await connection.execute(
                        text('SELECT pg_try_advisory_xact_lock(7182643930231231)')
                    )
                ).scalar_one()
                yield acquired

    async def sync(self, actor_id: UUID, limit: int, page: str | None) -> dict:
        async with self.exclusive() as acquired:
            if not acquired:
                raise GmailOAuthError(
                    'A Gmail sync is already running. Retry later.', 409
                )
            self.storage.configured()
            token = await self.oauth.access_token()
            listing = await self.oauth.google.messages(token, limit, page)
            result = dict(
                messages_scanned=0,
                imported=0,
                skipped=0,
                failed=0,
                items=[],
                next_page_token=listing.get('nextPageToken'),
            )
            for entry in listing.get('messages', []):
                message_id = entry['id']
                result['messages_scanned'] += 1
                try:
                    message = await self.oauth.google.message(token, message_id)
                except GmailOAuthError:
                    result['failed'] += 1
                    result['items'].append(
                        dict(
                            message_id=message_id,
                            status='failed',
                            reason='Cannot read message; retry later.',
                        )
                    )
                    continue
                payload = message.get('payload', {})
                headers = {
                    h['name'].lower(): h.get('value', '')
                    for h in payload.get('headers', [])
                    if 'name' in h
                }
                for path, part in parts(payload):
                    name = PurePosixPath(str(part['filename']).replace('\\', '/')).name
                    suffix = PurePosixPath(name).suffix.lower()
                    item = dict(message_id=message_id, filename=name)
                    if suffix not in ALLOWED_CV_EXTENSIONS:
                        result['skipped'] += 1
                        result['items'].append(
                            dict(
                                item, status='skipped', reason='Unsupported file type.'
                            )
                        )
                        continue
                    try:
                        outcome = await self.import_part(
                            token,
                            message_id,
                            path,
                            part,
                            name,
                            headers,
                            actor_id,
                            raw_headers=payload.get('headers', []),
                        )
                        st = outcome['status']
                        result[st] += 1
                        payload_out = {
                            k: v for k, v in outcome.items() if k != 'status'
                        }
                        result['items'].append(dict(item, status=st, **payload_out))
                    except GmailOAuthError as error:
                        result['failed'] += 1
                        result['items'].append(
                            dict(item, status='failed', reason=error.detail)
                        )
                    except Exception as error:
                        # Never expose DB statements, credentials or message bodies.
                        logger.error(
                            'CV import persistence failed',
                            message_id=message_id,
                            error_type=type(error).__name__,
                        )
                        result['failed'] += 1
                        result['items'].append(
                            dict(
                                item,
                                status='failed',
                                reason='Could not persist CV. Retry this page.',
                            )
                        )
            return result

    async def import_part(
        self, token, message_id, path, part, name, headers, actor_id, raw_headers=None
    ):
        mailbox = self.oauth.config.mailbox.strip().lower()
        part_id = str(part.get('partId') or path)
        identity = digest(f'{mailbox}\n{message_id}\n{part_id}')
        cv_id = uuid5(NAMESPACE_URL, 'gmail-cv:' + identity)
        candidate_id = uuid5(NAMESPACE_URL, 'gmail-candidate:' + identity)
        file_id = uuid5(NAMESPACE_URL, 'gmail-file:' + identity)
        suffix = PurePosixPath(name).suffix.lower()
        key = f'{self.storage.config.prefix.strip("/")}/{identity}{suffix}'.lstrip('/')
        async with self.oauth.conn.async_sessionmaker() as session, session.begin():
            if session.bind.dialect.name == 'postgresql':
                # Across processes, serialize each attachment until the DB commit.
                await session.execute(
                    text('SELECT pg_advisory_xact_lock(:key)'),
                    {'key': int(identity[:15], 16)},
                )
            if await session.get(GmailCvImport, identity) is not None:
                return {'status': 'skipped', 'reason': 'Already imported.'}
            hint = routing_hint(
                raw_headers
                if raw_headers is not None
                else [{'name': k, 'value': v} for k, v in headers.items()],
                mailbox,
            )
            route = await resolve_route(session, hint)
            if route.session_id is None:
                return {
                    'status': 'skipped',
                    'reason': (
                        'Cannot create CV without a recruitment session '
                        f'({route.status}: {route.reason}).'
                    ),
                }
            body = part.get('body', {})
            max_size = settings.upload.max_file_size_bytes
            if int(body.get('size', 0)) > max_size:
                raise GmailOAuthError('CV exceeds the configured file size limit.')
            if body.get('attachmentId'):
                body = await self.oauth.google.attachment(
                    token, message_id, body['attachmentId']
                )
            encoded = body.get('data', '')
            if not isinstance(encoded, str) or len(encoded) > ((max_size + 2) // 3) * 4:
                raise GmailOAuthError('Invalid or oversized attachment.')
            try:
                content = base64.b64decode(
                    encoded + '=' * (-len(encoded) % 4), altchars=b'-_', validate=True
                )
            except (ValueError, binascii.Error):
                raise GmailOAuthError('Invalid attachment encoding.') from None
            if not content or len(content) > max_size:
                raise GmailOAuthError('CV is empty or exceeds the file size limit.')
            if suffix == '.pdf' and not content.startswith(b'%PDF-'):
                raise GmailOAuthError('Attachment is not a PDF file.')
            if suffix == '.docx':
                try:
                    with zipfile.ZipFile(io.BytesIO(content)) as document:
                        if not {'[Content_Types].xml', 'word/document.xml'} <= set(
                            document.namelist()
                        ):
                            raise ValueError
                except (zipfile.BadZipFile, ValueError):
                    raise GmailOAuthError('Attachment is not a DOCX file.') from None
            if len(name) > 500:
                raise GmailOAuthError('Attachment filename is too long.')
            mime = (
                'application/pdf'
                if suffix == '.pdf'
                else 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            )
            # Deterministic key: a crash after S3 upload retries the same object.
            # A retry cannot create another CV: inserts and import marker commit together.
            await self.storage.put(key, content, mime)
            await session.execute(
                insert(CandidateModel).values(
                    id=candidate_id,
                    full_name=PurePosixPath(name).stem[:255],
                    created_by=actor_id,
                )
            )
            await session.execute(
                insert(CvModel).values(
                    id=cv_id,
                    candidate_id=candidate_id,
                    recruitment_session_id=route.session_id,
                    title=PurePosixPath(name).stem[:255],
                    status=CvStatus.DRAFT,
                    processing_status=CvProcessingStatus.PENDING,
                    created_by=actor_id,
                )
            )
            await session.execute(
                insert(CvFileModel).values(
                    id=file_id,
                    cv_id=cv_id,
                    file_name=name,
                    file_path=f's3://{self.storage.config.bucket}/{key}',
                    file_type=CvFileType[suffix[1:].upper()],
                    file_size=len(content),
                    processing_status=CvProcessingStatus.PENDING,
                    is_primary=True,
                    created_by=actor_id,
                )
            )
            session.add(
                GmailCvImport(
                    id=identity,
                    mailbox=mailbox,
                    message_id=message_id,
                    part_id=part_id,
                    sender=headers.get('from', '')[:500],
                    subject=headers.get('subject', ''),
                    filename=name,
                    s3_key=key,
                    cv_id=cv_id,
                    cv_file_id=file_id,
                    recruitment_session_id=route.session_id,
                    recipient_addresses=json.dumps(hint.recipients),
                    intake_status=route.status,
                    routing_reason=route.reason,
                    imported_at=datetime.now(UTC),
                )
            )
            from modules.notifications.events import notify_cv_received

            await notify_cv_received(
                session, cv_id=cv_id, session_id=route.session_id, import_id=identity
            )
        return {
            'status': 'imported',
            'cv_id': str(cv_id),
            'cv_file_id': str(file_id),
            'recruitment_session_id': str(route.session_id),
            'assigned_hr_id': str(route.assigned_hr_id)
            if route.assigned_hr_id
            else None,
            'intake_status': route.status,
            'routing_reason': route.reason,
        }
