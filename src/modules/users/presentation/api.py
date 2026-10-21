from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, Query, status

from core.config import settings
from modules.auth.presentation.dependencies import require_admin
from modules.users.application.use_cases.create_user import (
    CreateUserCommand,
    CreateUserHandler,
)
from modules.users.application.use_cases.get_user import (
    GetUserCommand,
    GetUserHandler,
)
from modules.users.application.use_cases.list_users import (
    ListUsersHandler,
)
from modules.users.domain.interfaces.repositories import UserRepositoryABC
from modules.users.domain.entities import User
from modules.users.domain.queries import UserListQuery
from modules.users.presentation.dtos import (
    CreateUserRequestDTO,
    PartialUpdateUserRequestDTO,
    UpdateUserRequestDTO,
    UserStatusRequestDTO,
    UserDTO,
)
from shared.application.instrumentation import (
    CreationUseCaseInstrumentation,
    ListingUseCaseInstrumentation,
    RetrievalUseCaseInstrumentation,
)
from shared.presentation.responses import (
    DataResponse,
    MessageResponse,
    PaginatedResponse,
    data_response,
    message_response,
    paginated_response,
)

router = APIRouter(
    prefix='/users',
    tags=['users'],
    route_class=DishkaRoute,
    dependencies=[Depends(require_admin)],
)


@router.get('/{id_}')
async def get_user(
    id_: UUID,
    repo: FromDishka[UserRepositoryABC],
    instrumentation: FromDishka[RetrievalUseCaseInstrumentation],
) -> DataResponse[UserDTO]:
    command = GetUserCommand(id=id_)
    handler = GetUserHandler(user_repository=repo, instrumentation=instrumentation)

    result = await handler.handle(command)
    if not result:
        raise result.unwrap_error()

    return data_response(UserDTO.from_entity(result.unwrap_value()))


@router.get('/')
async def list_users(
    query: Annotated[UserListQuery, Query()],
    repo: FromDishka[UserRepositoryABC],
    instrumentation: FromDishka[ListingUseCaseInstrumentation],
) -> PaginatedResponse[UserDTO]:
    query = query.model_copy(
        update={'page_size': min(query.page_size, settings.query.max_records_per_page)}
    )
    handler = ListUsersHandler(user_repository=repo, instrumentation=instrumentation)
    result = await handler.handle(query)

    if not result:
        raise result.unwrap_error()

    users = result.unwrap_value()
    return paginated_response(
        data=[UserDTO.from_entity(u) for u in users],
        total=users.total_stored,
        page=query.page,
        page_size=query.page_size,
        skip=(query.page - 1) * query.page_size,
    )


@router.post('/', status_code=status.HTTP_201_CREATED)
async def create_user(
    dto: CreateUserRequestDTO,
    repo: FromDishka[UserRepositoryABC],
    instrumentation: FromDishka[CreationUseCaseInstrumentation],
) -> DataResponse[UserDTO]:
    command = CreateUserCommand(
        username=dto.username,
        fullname=dto.fullname,
        email=dto.email,
        gender=dto.gender,
        role=dto.role,
        phone_number=dto.phone_number,
        avatar_url=dto.avatar_url,
    )
    handler = CreateUserHandler(user_repository=repo, instrumentation=instrumentation)
    result = await handler.handle(command)

    if not result:
        raise result.unwrap_error()

    return data_response(UserDTO.from_entity(result.unwrap_value()))


@router.put('/{id_}')
async def update_user(
    id_: UUID,
    dto: UpdateUserRequestDTO,
    actor: Annotated[User, Depends(require_admin)],
    repo: FromDishka[UserRepositoryABC],
) -> DataResponse[UserDTO]:
    updated = await repo.manage(actor.id, id_, dto.model_dump())
    return data_response(UserDTO.from_entity(updated))


@router.patch('/{id_}')
async def partially_update_user(
    id_: UUID,
    dto: PartialUpdateUserRequestDTO,
    actor: Annotated[User, Depends(require_admin)],
    repo: FromDishka[UserRepositoryABC],
) -> DataResponse[UserDTO]:
    updated = await repo.manage(actor.id, id_, dto.model_dump(exclude_unset=True))
    return data_response(UserDTO.from_entity(updated))


@router.patch('/{id_}/status')
async def change_user_status(
    id_: UUID,
    dto: UserStatusRequestDTO,
    actor: Annotated[User, Depends(require_admin)],
    repo: FromDishka[UserRepositoryABC],
) -> DataResponse[UserDTO]:
    updated = await repo.manage(actor.id, id_, {'is_active': dto.is_active})
    return data_response(UserDTO.from_entity(updated))


@router.delete('/{id_}', status_code=status.HTTP_200_OK)
async def delete_user(
    id_: UUID,
    actor: Annotated[User, Depends(require_admin)],
    repo: FromDishka[UserRepositoryABC],
) -> MessageResponse:
    await repo.manage(actor.id, id_, {}, delete=True)
    return message_response('User deleted successfully.')
