from urllib.parse import quote

import httpx

SCOPE = 'https://www.googleapis.com/auth/gmail.readonly'
SEND_SCOPE = 'https://www.googleapis.com/auth/gmail.send'
OAUTH_SCOPES = SCOPE + ' ' + SEND_SCOPE


class GmailOAuthError(Exception):
    def __init__(self, detail: str, status: int = 400) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status = status


class GmailSendUncertain(GmailOAuthError):
    """The provider may have accepted the message; never resend blindly."""


class GoogleGmailClient:
    async def send(self, access_token: str, raw: str) -> dict:
        try:
            async with httpx.AsyncClient(timeout=30, follow_redirects=False) as client:
                response = await client.post(
                    'https://gmail.googleapis.com/gmail/v1/users/me/messages/send',
                    headers={'Authorization': f'Bearer {access_token}'},
                    json={'raw': raw},
                )
        except httpx.HTTPError:
            raise GmailSendUncertain(
                'Không xác định Gmail đã nhận thư hay chưa. Kiểm tra thư đã gửi trước khi xử lý tiếp.',
                502,
            ) from None
        if response.status_code == 403:
            raise GmailOAuthError(
                'Gmail chưa cấp quyền gửi hoặc bị giới hạn. HR Manager cần cấp gmail.send qua kết nối lại Gmail và kiểm tra quota.',
                503,
            )
        if response.status_code == 401:
            raise GmailOAuthError(
                'Quyền Gmail hết hạn. Kết nối lại rồi thử gửi lại.', 409
            )
        if response.status_code == 429:
            raise GmailOAuthError('Gmail giới hạn gửi. Thử lại sau.', 503)
        if 400 <= response.status_code < 500:
            raise GmailOAuthError(
                'Gmail từ chối gửi thư. Kiểm tra nội dung và cấu hình.', 422
            )
        try:
            data = response.json()
        except ValueError:
            data = None
        if (
            response.status_code >= 300
            or not isinstance(data, dict)
            or not data.get('id')
        ):
            raise GmailSendUncertain(
                'Chưa xác định kết quả gửi từ Gmail; không tự động gửi lại.', 502
            )
        return data

    async def get(
        self, access_token: str, path: str, params: dict | None = None
    ) -> dict:
        try:
            async with httpx.AsyncClient(timeout=30, follow_redirects=False) as client:
                response = await client.get(
                    'https://gmail.googleapis.com/gmail/v1/users/me/' + path,
                    headers={'Authorization': f'Bearer {access_token}'},
                    params=params,
                )
            if response.status_code == 401:
                raise GmailOAuthError(
                    'Gmail access expired. Retry or reconnect Gmail.', 409
                )
            if response.status_code in (403, 429):
                raise GmailOAuthError(
                    'Gmail permission or quota limit. Retry later.', 503
                )
            if response.status_code == 404:
                raise GmailOAuthError(
                    'Gmail message or history is no longer available.', 404
                )
            if response.status_code >= 400:
                raise GmailOAuthError(
                    'Cannot read this Gmail message or attachment.', 502
                )
            body = response.json()
            if not isinstance(body, dict):
                raise ValueError
            return body
        except (httpx.HTTPError, ValueError):
            raise GmailOAuthError('Cannot read Gmail. Retry later.', 502) from None

    async def messages(self, token: str, limit: int, page: str | None) -> dict:
        params = {'q': 'in:inbox has:attachment -in:sent', 'maxResults': limit}
        if page:
            params['pageToken'] = page
        return await self.get(token, 'messages', params)

    async def profile(self, token: str) -> dict:
        return await self.get(token, 'profile')

    async def history(
        self, token: str, history_id: str, limit: int, page: str | None
    ) -> dict:
        params = {
            'startHistoryId': history_id,
            'maxResults': limit,
            'historyTypes': ['messageAdded', 'labelAdded'],
            'labelId': 'INBOX',
        }
        if page:
            params['pageToken'] = page
        return await self.get(token, 'history', params)

    async def message(self, token: str, message_id: str) -> dict:
        return await self.get(
            token, 'messages/' + quote(message_id, safe=''), {'format': 'full'}
        )

    async def attachment(self, token: str, message_id: str, attachment_id: str) -> dict:
        return await self.get(
            token,
            'messages/'
            + quote(message_id, safe='')
            + '/attachments/'
            + quote(attachment_id, safe=''),
        )

    async def token(self, data: dict) -> dict:
        try:
            async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
                response = await client.post(
                    'https://oauth2.googleapis.com/token', data=data
                )
            body = response.json()
        except (httpx.HTTPError, ValueError):
            raise GmailOAuthError(
                'Cannot contact Google. Start the connection again.', 502
            ) from None
        if not isinstance(body, dict):
            raise GmailOAuthError('Invalid Google token response.', 502)
        if response.status_code >= 400:
            # Never return Google's response body or credentials to callers/logs.
            if body.get('error') == 'invalid_grant':
                raise GmailOAuthError(
                    'Google authorization expired or was revoked. Connect again.', 409
                )
            raise GmailOAuthError(
                'Google token exchange failed. Check OAuth settings and connect again.',
                502,
            )
        if not isinstance(body.get('access_token'), str) or not body['access_token']:
            raise GmailOAuthError('Google did not return an access token.', 502)
        if str(body.get('token_type', '')).lower() != 'bearer':
            raise GmailOAuthError('Unsupported Google token type.', 502)
        try:
            expires = int(body['expires_in'])
            if not 0 < expires <= 86400:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise GmailOAuthError('Invalid Google token expiry.', 502) from None
        body['expires_in'] = expires
        return body

    async def mailbox(self, access_token: str) -> str:
        try:
            async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
                response = await client.get(
                    'https://gmail.googleapis.com/gmail/v1/users/me/profile',
                    headers={'Authorization': f'Bearer {access_token}'},
                )
            body = response.json()
            email = body.get('emailAddress') if isinstance(body, dict) else None
        except (httpx.HTTPError, ValueError):
            raise GmailOAuthError(
                'Cannot verify Gmail mailbox with Google.', 502
            ) from None
        if (
            response.status_code >= 400
            or not isinstance(email, str)
            or '@' not in email
        ):
            raise GmailOAuthError(
                'Google did not grant access to the Gmail mailbox.', 409
            )
        return email.strip().lower()
