from uuid import UUID

from modules.users.domain.entities import User
from shared.application.instrumentation import (
    CreationUseCaseInstrumentation,
    ListingUseCaseInstrumentation,
    RetrievalUseCaseInstrumentation,
)
from shared.domain.bases.error import Error


class CreateUserInstrumentation(CreationUseCaseInstrumentation[User]):
    def before(self, user: User) -> None:
        self._logger.info('Creating user', user_id=user.id)

    def after(self, user: User) -> None:
        self._logger.info('User created', user_id=user.id)

    def error(self, error: Exception) -> None:
        self._logger.exception('Error creating user', exc_info=error)

    def validation_error(self, error: Error) -> None:
        self._logger.warning(
            'Validation error creating user', detail=error.detail, extra=error.extra
        )


class GetUserInstrumentation(RetrievalUseCaseInstrumentation[User]):
    def before(self, id_: UUID) -> None:
        self._logger.info('Getting user', user_id=id_)

    def after(self, user: User) -> None:
        self._logger.info('User got', user_id=user.id)

    def error(self, error: Exception) -> None:
        self._logger.exception('Error getting user', exc_info=error)

    def not_found(self, id_: UUID) -> None:
        self._logger.warning('User not found', user_id=id_)


class ListUsersInstrumentation(ListingUseCaseInstrumentation[User]):
    def before(self) -> None:
        self._logger.info('Listing users')

    def after(self, users: list[User]) -> None:
        self._logger.info('Users listed', users_count=len(users))

    def error(self, error: Exception) -> None:
        self._logger.exception('Error listing users', exc_info=error)
