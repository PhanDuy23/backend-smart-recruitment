from pydantic import SecretStr
from sqlactive import DBConnection
from sqlalchemy import func, select

from modules.auth.application.login import LoginAccount, LoginRepositoryABC
from modules.users.infrastructure.persistence.models.orm import UserModel


class SQLLoginRepository(LoginRepositoryABC):
    def __init__(self, conn: DBConnection) -> None:
        self._conn = conn

    async def find_by_email(self, email: str) -> LoginAccount | None:
        async with self._conn.async_sessionmaker() as session:
            result = await session.execute(
                select(UserModel).where(func.lower(UserModel.email) == email).limit(2),
            )
            accounts = result.scalars().all()
            # Do not pick an arbitrary identity if legacy emails differ only in case.
            if len(accounts) != 1:
                return None
            model = accounts[0]
            return LoginAccount(
                user=model.to_entity(), password_hash=SecretStr(model.password)
            )
