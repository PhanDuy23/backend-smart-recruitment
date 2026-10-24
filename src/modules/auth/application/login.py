from abc import ABC, abstractmethod
from dataclasses import dataclass

from pydantic import SecretStr
from starlette.concurrency import run_in_threadpool

from modules.users.domain.entities import User
from shared.utils.hash import encrypt_secret, verify_secret


@dataclass
class LoginAccount:
    user: User
    password_hash: SecretStr


class LoginRepositoryABC(ABC):
    @abstractmethod
    async def find_by_email(self, email: str) -> LoginAccount | None: ...


class InvalidCredentialsError(Exception):
    pass


class AccountDisabledError(Exception):
    pass


class LoginHandler:
    def __init__(self, repository: LoginRepositoryABC) -> None:
        self._repository = repository
        self._dummy_hash: str | None = None

    async def handle(self, email: str, password: SecretStr) -> User:
        account = await self._repository.find_by_email(email.strip().lower())
        # Unknown emails still perform bcrypt verification.
        if self._dummy_hash is None:
            self._dummy_hash = await run_in_threadpool(
                encrypt_secret, 'dummy-login-password'
            )
        stored_hash = (
            account.password_hash.get_secret_value() if account else self._dummy_hash
        )
        try:
            valid = await run_in_threadpool(verify_secret, password, stored_hash)
        except (ValueError, TypeError):
            valid = False
        if not valid or account is None or account.user.is_deleted:
            raise InvalidCredentialsError
        if not account.user.is_active:
            raise AccountDisabledError
        return account.user
