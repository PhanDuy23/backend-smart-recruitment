import base64
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode, urlsplit
from uuid import UUID

from cryptography.fernet import Fernet, InvalidToken
from sqlactive import DBConnection
from sqlalchemy import delete, update

from core.config import GmailConfig
from modules.email_cv.google_client import (
    SCOPE,
    OAUTH_SCOPES,
    GmailOAuthError,
    GoogleGmailClient,
)
from modules.email_cv.models import GmailConnection, GmailSyncState, OAuthState
from modules.users.domain.enums import Role
from modules.users.infrastructure.persistence.models.orm import UserModel


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class GmailOAuthService:
    def __init__(
        self, conn: DBConnection, config: GmailConfig, google: GoogleGmailClient
    ) -> None:
        self.conn = conn
        self.config = config
        self.google = google

    def cipher(self) -> Fernet:
        try:
            return Fernet(self.config.token_encryption_key.get_secret_value().encode())
        except (ValueError, TypeError):
            raise GmailOAuthError(
                'Configure a valid GMAIL__TOKEN_ENCRYPTION_KEY.', 503
            ) from None

    def configured(self) -> None:
        c = self.config
        uri = urlsplit(c.redirect_uri)
        if (
            not c.client_id.strip()
            or not c.client_secret.get_secret_value()
            or '@' not in c.mailbox
        ):
            raise GmailOAuthError('Gmail OAuth is not configured.', 503)
        if (
            uri.path != '/api/v1/email-cv/oauth/callback'
            or uri.query
            or uri.fragment
            or uri.username
            or uri.password
        ):
            raise GmailOAuthError('Invalid Gmail redirect URI configuration.', 503)
        if not uri.hostname or (
            uri.scheme != 'https'
            and not (
                uri.scheme == 'http' and uri.hostname in ('localhost', '127.0.0.1')
            )
        ):
            raise GmailOAuthError(
                'Gmail callback requires HTTPS (HTTP allowed on localhost).', 503
            )
        self.cipher()

    async def start(self, admin_id: UUID) -> tuple[str, str]:
        self.configured()
        state, browser, verifier = (
            secrets.token_urlsafe(32),
            secrets.token_urlsafe(32),
            secrets.token_urlsafe(64),
        )
        now = datetime.now(UTC)
        async with self.conn.async_sessionmaker() as session, session.begin():
            await session.execute(
                delete(OAuthState).where(OAuthState.expires_at <= now)
            )
            session.add(
                OAuthState(
                    state_hash=digest(state),
                    browser_hash=digest(browser),
                    admin_id=admin_id,
                    verifier_encrypted=self.cipher()
                    .encrypt(verifier.encode())
                    .decode(),
                    expires_at=now + timedelta(minutes=10),
                )
            )
        challenge = (
            base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
            .rstrip(b'=')
            .decode()
        )
        url = 'https://accounts.google.com/o/oauth2/v2/auth?' + urlencode(
            {
                'client_id': self.config.client_id,
                'redirect_uri': self.config.redirect_uri,
                'response_type': 'code',
                'scope': OAUTH_SCOPES,
                'access_type': 'offline',
                'prompt': 'consent',
                'state': state,
                'login_hint': self.config.mailbox,
                'code_challenge': challenge,
                'code_challenge_method': 'S256',
            }
        )
        return url, browser

    async def callback(
        self, state: str, browser: str, code: str | None, denied: bool
    ) -> str:
        self.configured()
        # Consume only with the matching browser; atomic DELETE prevents replay.
        async with self.conn.async_sessionmaker() as session, session.begin():
            flow = (
                await session.execute(
                    delete(OAuthState)
                    .where(
                        OAuthState.state_hash == digest(state),
                        OAuthState.browser_hash == digest(browser),
                        OAuthState.expires_at > datetime.now(UTC),
                    )
                    .returning(OAuthState.admin_id, OAuthState.verifier_encrypted)
                )
            ).first()
            if flow is None:
                raise GmailOAuthError(
                    'Invalid, expired or already used OAuth state. Connect again.'
                )
        if denied:
            raise GmailOAuthError('Gmail access was not granted. Connect again.')
        if not code:
            raise GmailOAuthError('Missing Google authorization code. Connect again.')
        try:
            verifier = self.cipher().decrypt(flow.verifier_encrypted.encode()).decode()
        except InvalidToken:
            raise GmailOAuthError(
                'OAuth encryption key changed. Connect again.', 409
            ) from None
        async with self.conn.async_sessionmaker() as session:
            admin = await session.get(UserModel, flow.admin_id)
            if (
                admin is None
                or not admin.is_active
                or admin.deleted_at is not None
                or admin.role != Role.HR_MANAGER
            ):
                raise GmailOAuthError(
                    'The initiating HR Manager no longer has permission.', 403
                )
        body = await self.google.token(
            {
                'code': code,
                'client_id': self.config.client_id,
                'client_secret': self.config.client_secret.get_secret_value(),
                'redirect_uri': self.config.redirect_uri,
                'grant_type': 'authorization_code',
                'code_verifier': verifier,
            }
        )
        if not set(OAUTH_SCOPES.split()) <= set(str(body.get('scope', '')).split()):
            raise GmailOAuthError(
                'Cần cấp quyền đọc và gửi Gmail. Kết nối lại và chấp thuận cả hai quyền.',
                409,
            )
        mailbox = await self.google.mailbox(body['access_token'])
        if mailbox != self.config.mailbox.strip().lower():
            raise GmailOAuthError(
                'Wrong Gmail account. Connect the configured recruitment mailbox.', 409
            )
        if not isinstance(body.get('refresh_token'), str) or not body['refresh_token']:
            raise GmailOAuthError(
                'Google did not return offline access. Grant consent again.', 409
            )
        now = datetime.now(UTC)
        cipher = self.cipher()
        async with self.conn.async_sessionmaker() as session, session.begin():
            # Re-check permission after Google responses, before persisting credentials.
            admin = await session.get(UserModel, flow.admin_id, with_for_update=True)
            if (
                admin is None
                or not admin.is_active
                or admin.deleted_at is not None
                or admin.role != Role.HR_MANAGER
            ):
                raise GmailOAuthError(
                    'The initiating HR Manager no longer has permission.', 403
                )
            if session.bind.dialect.name == 'postgresql':
                from sqlalchemy.dialects.postgresql import insert
            else:
                from sqlalchemy.dialects.sqlite import insert
            values = dict(
                id='recruitment',
                mailbox=mailbox,
                client_id=self.config.client_id,
                access_encrypted=cipher.encrypt(body['access_token'].encode()).decode(),
                refresh_encrypted=cipher.encrypt(
                    body['refresh_token'].encode()
                ).decode(),
                expires_at=now + timedelta(seconds=body['expires_in']),
                connected_at=now,
                connected_by=flow.admin_id,
                requires_reconnect=False,
            )
            stmt = insert(GmailConnection).values(**values)
            await session.execute(
                stmt.on_conflict_do_update(index_elements=['id'], set_=values)
            )
            await session.execute(
                update(GmailSyncState)
                .where(GmailSyncState.id == 'recruitment')
                .values(
                    next_poll_at=None,
                    consecutive_failures=0,
                    last_error=None,
                )
            )
        return mailbox

    async def status(self) -> dict:
        try:
            self.configured()
        except GmailOAuthError:
            return {
                'configured': False,
                'connected': False,
                'mailbox': self.config.mailbox,
                'requires_reconnect': False,
            }
        async with self.conn.async_sessionmaker() as session:
            connection = await session.get(GmailConnection, 'recruitment')
        if connection is None:
            return {
                'configured': True,
                'connected': False,
                'mailbox': self.config.mailbox,
                'requires_reconnect': False,
            }
        reconnect = (
            connection.requires_reconnect
            or connection.client_id != self.config.client_id
            or connection.mailbox != self.config.mailbox.strip().lower()
        )
        cipher = self.cipher()
        try:
            cipher.decrypt(connection.access_encrypted.encode())
            refresh = cipher.decrypt(connection.refresh_encrypted.encode()).decode()
        except InvalidToken:
            reconnect = True
            refresh = ''
        if not reconnect and utc(connection.expires_at) <= datetime.now(
            UTC
        ) + timedelta(seconds=60):
            try:
                body = await self.google.token(
                    {
                        'client_id': self.config.client_id,
                        'client_secret': self.config.client_secret.get_secret_value(),
                        'grant_type': 'refresh_token',
                        'refresh_token': refresh,
                    }
                )
                if 'scope' in body and SCOPE not in str(body['scope']).split():
                    raise GmailOAuthError(
                        'Gmail permission was revoked. Connect again.', 409
                    )
                if (
                    await self.google.mailbox(body['access_token'])
                    != connection.mailbox
                ):
                    raise GmailOAuthError('Gmail account mismatch. Connect again.', 409)
                expires = datetime.now(UTC) + timedelta(seconds=body['expires_in'])
                async with self.conn.async_sessionmaker() as session, session.begin():
                    await session.execute(
                        update(GmailConnection)
                        .where(
                            GmailConnection.id == 'recruitment',
                            GmailConnection.refresh_encrypted
                            == connection.refresh_encrypted,
                        )
                        .values(
                            access_encrypted=cipher.encrypt(
                                body['access_token'].encode()
                            ).decode(),
                            refresh_encrypted=cipher.encrypt(
                                (body.get('refresh_token') or refresh).encode()
                            ).decode(),
                            expires_at=expires,
                        )
                    )
                connection.expires_at = expires
            except GmailOAuthError as error:
                if error.status != 409:
                    raise
                reconnect = True
                async with self.conn.async_sessionmaker() as session, session.begin():
                    await session.execute(
                        update(GmailConnection)
                        .where(
                            GmailConnection.id == 'recruitment',
                            GmailConnection.refresh_encrypted
                            == connection.refresh_encrypted,
                        )
                        .values(requires_reconnect=True)
                    )
        return {
            'configured': True,
            'connected': not reconnect,
            'mailbox': connection.mailbox,
            'requires_reconnect': reconnect,
            'connected_at': utc(connection.connected_at),
            'access_token_expires_at': utc(connection.expires_at),
        }

    async def access_token(self) -> str:
        state = await self.status()  # Refresh expiring access tokens first.
        if not state['configured'] or not state['connected']:
            raise GmailOAuthError('Connect the recruitment Gmail before syncing.', 409)
        async with self.conn.async_sessionmaker() as session:
            connection = await session.get(GmailConnection, 'recruitment')
        if connection is None:
            raise GmailOAuthError('Connect Gmail again.', 409)
        try:
            return self.cipher().decrypt(connection.access_encrypted.encode()).decode()
        except InvalidToken:
            raise GmailOAuthError(
                'Cannot decrypt Gmail access. Connect again.', 409
            ) from None
