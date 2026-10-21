from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt

from core.config import AuthConfig
from modules.users.domain.entities import User


class TokenConfigurationError(Exception):
    pass


class InvalidAccessTokenError(Exception):
    pass


class AccessTokenService:
    def __init__(self, config: AuthConfig) -> None:
        self._config = config

    def ensure_configured(self) -> None:
        if len(self._config.secret_key.get_secret_value().encode('utf-8')) < 32:
            raise TokenConfigurationError

    def verify(self, token: str) -> UUID:
        self.ensure_configured()
        try:
            claims = jwt.decode(
                token,
                self._config.secret_key.get_secret_value(),
                algorithms=['HS256'],
                issuer='smart-recruitment',
                audience='smart-recruitment-api',
                options={
                    'require': ['sub', 'iat', 'exp', 'jti', 'token_type', 'iss', 'aud'],
                },
            )
            if claims['token_type'] != 'access':
                raise InvalidAccessTokenError
            return UUID(claims['sub'])
        except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError) as error:
            raise InvalidAccessTokenError from error

    def issue(self, user: User) -> tuple[str, int]:
        self.ensure_configured()
        now = datetime.now(UTC)
        expires_in = self._config.access_token_expire_minutes * 60
        token = jwt.encode(
            {
                'sub': str(user.id),
                'role': user.role.value,
                'iat': now,
                'exp': now + timedelta(seconds=expires_in),
                'jti': str(uuid4()),
                'token_type': 'access',
                'iss': 'smart-recruitment',
                'aud': 'smart-recruitment-api',
            },
            self._config.secret_key.get_secret_value(),
            algorithm='HS256',
        )
        return token, expires_in
