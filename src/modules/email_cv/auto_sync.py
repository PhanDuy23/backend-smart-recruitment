"""Durable, bounded Gmail polling. Importing never triggers extraction."""

import asyncio
import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import PurePosixPath

from core.logger import get_app_logger
from modules.cv.domain.constants import (
    ALLOWED_EMAIL_CV_EXTENSIONS as ALLOWED_CV_EXTENSIONS,
)
from modules.email_cv.google_client import GmailOAuthError
from modules.email_cv.models import GmailConnection, GmailSyncState
from modules.email_cv.service import utc
from modules.email_cv.sync import GmailCvSyncService, parts
from modules.users.domain.enums import Role
from modules.users.infrastructure.persistence.models.orm import UserModel

logger = get_app_logger('email_cv.auto_sync')


class GmailAutoSyncService:
    def __init__(self, sync: GmailCvSyncService):
        self.sync = sync
        self.oauth = sync.oauth
        self.config = sync.oauth.config
        self.conn = sync.oauth.conn

    async def status(self) -> dict:
        result = dict(
            enabled=self.config.auto_sync_enabled,
            interval_seconds=self.config.sync_interval_seconds,
            phase='disabled' if not self.config.auto_sync_enabled else 'waiting',
            last_checked_at=None,
            last_success_at=None,
            next_poll_at=None,
            last_error=None,
        )
        if not self.config.auto_sync_enabled:
            return result
        async with self.conn.async_sessionmaker() as db:
            state = await db.get(GmailSyncState, 'recruitment')
            if state and state.mailbox == self.config.mailbox.strip().lower():
                result.update(
                    phase='incremental' if state.history_id else 'initial_sync',
                    last_checked_at=state.last_checked_at,
                    last_success_at=state.last_success_at,
                    next_poll_at=state.next_poll_at,
                    last_error=state.last_error,
                )
        return result

    async def run(self):
        while True:
            try:
                await self.tick()
            except Exception as error:
                # Do not crash the API. Log type + message (no tokens); full traceback in dev.
                logger.exception(
                    'Automatic Gmail sync failed', error_type=type(error).__name__
                )
            await asyncio.sleep(self.config.sync_interval_seconds)

    async def tick(self):
        if not self.config.auto_sync_enabled:
            return
        async with self.sync.exclusive() as acquired:
            if not acquired:
                return
            now = datetime.now(UTC)
            async with self.conn.async_sessionmaker() as db:
                connection = await db.get(GmailConnection, 'recruitment')
                if connection is None:
                    return  # Not connected: no calls to Google.
                actor = await db.get(UserModel, connection.connected_by)
                if (
                    not actor
                    or not actor.is_active
                    or actor.deleted_at
                    or actor.role != Role.HR_MANAGER
                ):
                    return
                state = await db.get(GmailSyncState, 'recruitment')
            mailbox = self.config.mailbox.strip().lower()
            if state is None or state.mailbox != mailbox:
                state = GmailSyncState(
                    id='recruitment', mailbox=mailbox, consecutive_failures=0
                )
            if state.next_poll_at and utc(state.next_poll_at) > now:
                return
            state.last_checked_at = now
            try:
                token = await self.oauth.access_token()
                self.sync.storage.configured()
                if not state.history_id:
                    if not state.bootstrap_history_id:
                        profile = await self.oauth.google.profile(token)
                        if str(profile.get('emailAddress', '')).lower() != mailbox:
                            raise GmailOAuthError(
                                'Gmail mailbox mismatch. Connect again.', 409
                            )
                        baseline = str(profile.get('historyId', ''))
                        if not baseline.isdigit():
                            raise GmailOAuthError(
                                'Gmail did not return a valid history checkpoint.', 502
                            )
                        state.bootstrap_history_id = baseline
                        # Persist BEFORE reading Inbox; new arrivals during bootstrap are replayed.
                        await self.save(state)
                    page = await self.oauth.google.messages(
                        token, self.config.sync_batch_size, state.bootstrap_page_token
                    )
                    for item in page.get('messages', []):
                        await self.import_message(token, item['id'], actor.id)
                    state.bootstrap_page_token = page.get('nextPageToken')
                    if not state.bootstrap_page_token:
                        state.history_id = state.bootstrap_history_id
                        state.bootstrap_history_id = None
                else:
                    if not await self.incremental(token, state, actor.id):
                        return
                state.last_error = None
                state.consecutive_failures = 0
                state.last_success_at = datetime.now(UTC)
                state.next_poll_at = state.last_success_at + timedelta(
                    seconds=self.config.sync_interval_seconds
                )
                await self.save(state)
            except GmailOAuthError as error:
                # A stale bootstrap page must not strand initial synchronization forever.
                if (
                    error.status in (400, 404)
                    and not state.history_id
                    and state.bootstrap_page_token
                ):
                    state.bootstrap_page_token = None
                    state.bootstrap_history_id = None
                state.consecutive_failures = (state.consecutive_failures or 0) + 1
                delay = min(
                    max(
                        self.config.sync_max_backoff_seconds,
                        self.config.sync_interval_seconds,
                    ),
                    self.config.sync_interval_seconds
                    * 2 ** min(state.consecutive_failures, 10),
                )
                state.next_poll_at = datetime.now(UTC) + timedelta(
                    seconds=delay + random.uniform(0, 5)
                )
                state.last_error = error.detail[:1000]
                await self.save(state)
                logger.warning(
                    'Automatic Gmail sync deferred',
                    status=error.status,
                    retry_seconds=delay,
                )

    async def incremental(self, token, state, actor_id):
        if state.pending_batch:
            batch = json.loads(state.pending_batch)
        else:
            try:
                page = await self.oauth.google.history(
                    token,
                    state.history_id,
                    self.config.sync_batch_size,
                    state.history_page_token,
                )
            except GmailOAuthError as error:
                if error.status not in (400, 404):
                    raise
                state.history_id = None
                state.bootstrap_history_id = None
                state.bootstrap_page_token = None
                state.history_page_token = None
                state.pending_batch = None
                state.last_error = 'Mốc Gmail hết hạn; đang đồng bộ bù Inbox.'
                state.next_poll_at = datetime.now(UTC) + timedelta(
                    seconds=self.config.sync_interval_seconds
                )
                await self.save(state)
                return False
            identities = set()
            for record in page.get('history', []):
                for group in ('messagesAdded', 'labelsAdded'):
                    for entry in record.get(group, []):
                        if entry.get('message', {}).get('id'):
                            identities.add(entry['message']['id'])
            checkpoint = str(page.get('historyId', ''))
            if not checkpoint.isdigit():
                raise GmailOAuthError('Invalid Gmail history checkpoint.', 502)
            batch = dict(
                ids=sorted(identities),
                next_page=page.get('nextPageToken'),
                history_id=checkpoint,
            )
            state.pending_batch = json.dumps(batch)
            await self.save(state)
        # Bound actual message reads, even when one history record contains many IDs.
        for identity in batch['ids'][: self.config.sync_batch_size]:
            await self.import_message(token, identity, actor_id)
        batch['ids'] = batch['ids'][self.config.sync_batch_size :]
        if batch['ids']:
            state.pending_batch = json.dumps(batch)
        else:
            state.pending_batch = None
            state.history_page_token = batch['next_page']
            if not state.history_page_token:
                state.history_id = batch['history_id']
        return True

    async def save(self, state):
        async with self.conn.async_sessionmaker() as db, db.begin():
            await db.merge(state)

    async def import_message(self, token, identity, actor_id):
        try:
            message = await self.oauth.google.message(token, identity)
        except GmailOAuthError as error:
            if error.status == 404:
                return  # Deleted between notification and retrieval.
            raise
        labels = message.get('labelIds', [])
        if 'INBOX' not in labels or 'SENT' in labels:
            return
        payload = message.get('payload', {})
        raw_headers = payload.get('headers', [])
        headers = {
            str(h.get('name', '')).lower(): h.get('value', '') for h in raw_headers
        }
        for path, part in parts(payload):
            name = PurePosixPath(str(part['filename']).replace('\\', '/')).name
            if PurePosixPath(name).suffix.lower() in ALLOWED_CV_EXTENSIONS:
                # Same transaction/idempotency/S3 validation as the manual import.
                try:
                    await self.sync.import_part(
                        token,
                        identity,
                        path,
                        part,
                        name,
                        headers,
                        actor_id,
                        raw_headers=raw_headers,
                    )
                except GmailOAuthError as error:
                    if error.status not in (400, 404, 413):
                        raise
                    # Invalid/oversized attachments must not starve later valid CVs.
                    logger.warning(
                        'Automatic Gmail attachment skipped',
                        message_id=identity,
                        status=error.status,
                    )
