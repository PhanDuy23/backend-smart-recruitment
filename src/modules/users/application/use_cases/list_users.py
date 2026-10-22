from simple_result import Err, Ok, Result

from modules.users.domain.collections import UserCollection
from modules.users.domain.entities import User
from modules.users.domain.queries import UserListQuery
from modules.users.domain.interfaces.repositories import (
    UserRepositoryABC,
)
from shared.application.instrumentation import ListingUseCaseInstrumentation
from shared.application.interfaces.command_handler import CommandHandler


class ListUsersHandler(CommandHandler):
    def __init__(
        self,
        user_repository: UserRepositoryABC,
        instrumentation: ListingUseCaseInstrumentation[User] | None = None,
    ) -> None:
        self._user_repository = user_repository
        self._instrumentation = instrumentation or ListingUseCaseInstrumentation()

    async def handle(
        self, query: UserListQuery
    ) -> Result[UserCollection, Exception]:
        self._instrumentation.before()
        try:
            users, total = await self._user_repository.list_paginated(query)
        except Exception as error:
            self._instrumentation.error(error)
            return Err(error)
        self._instrumentation.after(users)
        return Ok(UserCollection(users, total))
