from dishka import Provider, Scope

from core.logger import get_app_logger
from modules.users.domain.interfaces.repositories import (
    UserRepositoryABC,
)
from modules.users.infrastructure.instrumentation.use_cases import (
    CreateUserInstrumentation,
    GetUserInstrumentation,
    ListUsersInstrumentation,
)
from modules.users.infrastructure.persistence.repositories.orm import (
    SQLiteUserRepository,
)
from shared.application.instrumentation import (
    CreationUseCaseInstrumentation,
    ListingUseCaseInstrumentation,
    RetrievalUseCaseInstrumentation,
)


def get_create_user_instrumentation() -> CreateUserInstrumentation:
    return CreateUserInstrumentation(logger=get_app_logger('users.create'))


def get_retrieve_user_instrumentation() -> GetUserInstrumentation:
    return GetUserInstrumentation(logger=get_app_logger('users.retrieve'))


def get_list_users_instrumentation() -> ListUsersInstrumentation:
    return ListUsersInstrumentation(logger=get_app_logger('users.list'))


provider = Provider(scope=Scope.APP)
provider.provide(SQLiteUserRepository, provides=UserRepositoryABC)
provider.provide(
    get_create_user_instrumentation,
    provides=CreationUseCaseInstrumentation,
)
provider.provide(
    get_retrieve_user_instrumentation,
    provides=RetrievalUseCaseInstrumentation,
)
provider.provide(
    get_list_users_instrumentation,
    provides=ListingUseCaseInstrumentation,
)
