from uuid import UUID

from pydantic import SecretStr
from sqlalchemy import func, select, update
from sqlactive import DBConnection

from modules.auth.application.change_password import PasswordRepositoryABC
from modules.auth.application.login import LoginAccount
from modules.users.infrastructure.persistence.models.orm import UserModel


class SQLPasswordRepository(PasswordRepositoryABC):
    def __init__(self, conn: DBConnection) -> None:
        self._conn = conn

    async def find_by_id(self, user_id: UUID) -> LoginAccount | None:
        async with self._conn.async_sessionmaker() as session:
            model = await session.scalar(
                select(UserModel).where(UserModel.id == user_id)
            )
            if model is None:
                return None
            return LoginAccount(
                user=model.to_entity(),
                password_hash=SecretStr(model.password),
            )

    async def replace_password(
        self,
        user_id: UUID,
        old_hash: SecretStr,
        new_hash: SecretStr,
    ) -> bool:
        async with self._conn.async_sessionmaker() as session, session.begin():
            changed_id = await session.scalar(
                update(UserModel)
                .where(
                    UserModel.id == user_id,
                    UserModel.password == old_hash.get_secret_value(),
                    UserModel.is_active.is_(True),
                    UserModel.deleted_at.is_(None),
                )
                .values(
                    password=new_hash.get_secret_value(),
                    must_change_password=False,
                    updated_at=func.now(),
                )
                .returning(UserModel.id)
            )
            return changed_id is not None
