from abc import ABC, abstractmethod
from uuid import UUID


from modules.users.domain.entities import User
from modules.users.domain.queries import UserListQuery
from shared.utils.validation_types import HashedSecretStr


class UserRepositoryABC(ABC):
    @abstractmethod
    async def manage(
        self, actor_id: UUID, user_id: UUID, changes: dict, *, delete: bool = False
    ) -> User: ...

    @abstractmethod
    async def list_paginated(self, query: UserListQuery) -> tuple[list[User], int]: ...

    @abstractmethod
    async def get_by_id(self, id_: UUID) -> User | None: ...

    @abstractmethod
    async def create(self, user: User, password: HashedSecretStr) -> User: ...
