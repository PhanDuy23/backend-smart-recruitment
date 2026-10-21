from dishka import Provider, Scope

from core.config import settings
from modules.auth.application.change_password import (
    ChangePasswordHandler,
    PasswordRepositoryABC,
)
from modules.auth.infrastructure.password_repository import SQLPasswordRepository
from modules.auth.application.login import LoginHandler, LoginRepositoryABC
from modules.auth.infrastructure.repository import SQLLoginRepository
from modules.auth.infrastructure.tokens import AccessTokenService


def get_token_service() -> AccessTokenService:
    return AccessTokenService(settings.auth)


provider = Provider(scope=Scope.APP)
provider.provide(SQLLoginRepository, provides=LoginRepositoryABC)
provider.provide(LoginHandler)
provider.provide(SQLPasswordRepository, provides=PasswordRepositoryABC)
provider.provide(ChangePasswordHandler)
provider.provide(get_token_service)
