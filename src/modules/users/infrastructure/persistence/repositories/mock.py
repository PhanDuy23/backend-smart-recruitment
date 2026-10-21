from uuid import UUID


from modules.users.domain.entities import User
from modules.users.domain.queries import UserListQuery
from modules.users.domain.exceptions import UserAlreadyExistsError
from modules.users.domain.interfaces.repositories import (
    UserRepositoryABC,
)
from modules.users.infrastructure.persistence.models.mock import (
    MockUserModel,
)
from shared.utils.validation_types import HashedSecretStr


class MockUserRepository(UserRepositoryABC):
    async def manage(
        self, actor_id: UUID, user_id: UUID, changes: dict, *, delete: bool = False
    ) -> User:
        from modules.users.domain.exceptions import (
            UserNotFoundError,
            UserManagementError,
        )
        from modules.users.domain.management import check_management
        import time

        actor = await self.get_by_id(actor_id)
        target = await self.get_by_id(user_id)
        if actor is None:
            raise UserManagementError('Administrator permission required.', status=403)
        if target is None or (target.is_deleted and not delete):
            raise UserNotFoundError(user_id)
        admins = sum(
            m.role.value == 'admin' and m.is_active and m.deleted_at is None
            for m in self._storage.values()
        )
        check_management(actor, target, changes, delete, admins)
        if delete:
            del self._storage[user_id]
            return target
        updated = User.model_validate({**target.model_dump(), **changes})
        if any(
            m.id != user_id
            and (
                m.username.lower() == updated.username.lower()
                or str(m.email).lower() == str(updated.email).lower()
            )
            for m in self._storage.values()
        ):
            raise UserAlreadyExistsError
        if updated.email != target.email:
            updated.is_verified = False
        updated.updated_at = time.time()
        model = self._storage[user_id]
        for field, value in updated.model_dump().items():
            setattr(model, field, value)
        return model.to_entity()

    def __init__(self) -> None:
        self._storage: dict[UUID, MockUserModel] = {}

    async def get_by_id(self, id_: UUID) -> User | None:
        user = self._storage.get(id_)
        return user.to_entity() if user else None

    async def list_paginated(self, query: UserListQuery) -> tuple[list[User], int]:
        users = [model.to_entity() for model in self._storage.values()]
        users = [user for user in users if not user.is_deleted]
        if query.role is not None:
            users = [user for user in users if user.role == query.role]
        if query.is_active is not None:
            users = [user for user in users if user.is_active == query.is_active]
        if query.search:
            users = [
                user
                for user in users
                if any(
                    query.search.lower() in value.lower()
                    for value in (user.username, user.fullname, str(user.email))
                )
            ]
        users.sort(key=lambda user: str(user.id))
        users.sort(
            key=lambda user: getattr(user, query.sort_by),
            reverse=query.sort_order == 'desc',
        )
        total = len(users)
        skip = (query.page - 1) * query.page_size
        return users[skip : skip + query.page_size], total

    async def create(self, user: User, password: HashedSecretStr) -> User:
        if any(
            str(existing.email).lower() == str(user.email).lower()
            or existing.username.lower() == user.username.lower()
            for existing in self._storage.values()
        ):
            raise UserAlreadyExistsError
        model = MockUserModel.from_entity(user, password)
        self._storage[model.id] = model
        return model.to_entity()

    def clear(self) -> None:
        self._storage.clear()
