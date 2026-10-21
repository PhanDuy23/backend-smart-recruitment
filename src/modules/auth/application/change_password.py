from abc import ABC, abstractmethod
from uuid import UUID

from pydantic import SecretStr
from starlette.concurrency import run_in_threadpool

from modules.auth.application.login import LoginAccount
from shared.utils.hash import encrypt_secret, verify_secret


class PasswordRepositoryABC(ABC):
    @abstractmethod
    async def find_by_id(self, user_id: UUID) -> LoginAccount | None: ...

    @abstractmethod
    async def replace_password(
        self,
        user_id: UUID,
        old_hash: SecretStr,
        new_hash: SecretStr,
    ) -> bool: ...


class IncorrectCurrentPasswordError(Exception):
    pass


class PasswordChangeUnavailableError(Exception):
    pass


class ChangePasswordHandler:
    def __init__(self, repository: PasswordRepositoryABC) -> None:
        self._repository = repository

    async def handle(
        self,
        user_id: UUID,
        current_password: SecretStr,
        new_password: SecretStr,
    ) -> None:
        account = await self._repository.find_by_id(user_id)
        if account is None or not account.user.is_active or account.user.is_deleted:
            raise PasswordChangeUnavailableError
        try:
            correct = await run_in_threadpool(
                verify_secret,
                current_password,
                account.password_hash.get_secret_value(),
            )
        except (ValueError, TypeError):
            correct = False
        if not correct:
            raise IncorrectCurrentPasswordError
        new_hash = SecretStr(await run_in_threadpool(encrypt_secret, new_password))
        changed = await self._repository.replace_password(
            user_id,
            account.password_hash,
            new_hash,
        )
        if not changed:
            # Do not overwrite another password change or a newly disabled account.
            raise PasswordChangeUnavailableError
