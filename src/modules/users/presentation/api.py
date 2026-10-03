from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Request, status

from core.config import settings
from modules.users.application.use_cases.create_user import (
    CreateUserCommand,
    CreateUserHandler,
)
from modules.users.application.use_cases.delete_user import (
    DeleteUserCommand,
    DeleteUserHandler,
)
from modules.users.application.use_cases.get_user import (
    GetUserCommand,
    GetUserHandler,
)
from modules.users.application.use_cases.list_users import (
    ListUsersCommand,
    ListUsersHandler,
)
from modules.users.application.use_cases.update_user import (
    PartialUpdateUserCommand,
    UpdateUserCommand,
    UpdateUserHandler,
)
from modules.users.domain.interfaces.repositories import UserRepositoryABC
from modules.users.presentation.dtos import (
    CreateUserRequestDTO,
    PartialUpdateUserRequestDTO,
    UpdateUserRequestDTO,
    UserDTO,
)
from shared.application.instrumentation import (
    CreationUseCaseInstrumentation,
    DeletionUseCaseInstrumentation,
    ListingUseCaseInstrumentation,
    RetrievalUseCaseInstrumentation,
    UpdateUseCaseInstrumentation,
)
from shared.helpers.odata_helper import ODataHelper
from shared.presentation.responses import (
    DataResponse,
    MessageResponse,
    NoContent,
    PaginatedResponse,
    data_response,
    message_response,
    paginated_response,
)

router = APIRouter(
    prefix='/users',
    tags=['users'],
    route_class=DishkaRoute,
)


@router.get('/{id_}')
async def get_user(
    id_: str,
    repo: FromDishka[UserRepositoryABC],
    instrumentation: FromDishka[RetrievalUseCaseInstrumentation],
) -> DataResponse[UserDTO]:
    command = GetUserCommand(id=id_)  # type: ignore
    handler = GetUserHandler(user_repository=repo, instrumentation=instrumentation)

    result = await handler.handle(command)
    if not result:
        raise result.unwrap_error()

    return data_response(UserDTO.from_entity(result.unwrap_value()))


@router.get('/')
async def list_users(
    request: Request,
    repo: FromDishka[UserRepositoryABC],
    instrumentation: FromDishka[ListingUseCaseInstrumentation],
) -> PaginatedResponse[UserDTO]:
    odata = ODataHelper.get_from_query(
        query_string=request.url.query,
        max_top=settings.query.max_records_per_page,
    )
    handler = ListUsersHandler(user_repository=repo, instrumentation=instrumentation)
    result = await handler.handle_with_count(ListUsersCommand(odata=odata))

    if not result:
        raise result.unwrap_error()

    users = result.unwrap_value()
    return paginated_response(
        data=[UserDTO.from_entity(u) for u in users],
        total=users.total_stored,
        page=odata.get_page(),
        page_size=odata.get_top(),
        skip=odata.get_skip(),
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
        password=dto.password,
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
    id_: str,
    dto: UpdateUserRequestDTO,
    repo: FromDishka[UserRepositoryABC],
    instrumentation: FromDishka[UpdateUseCaseInstrumentation],
) -> DataResponse[UserDTO]:
    command = UpdateUserCommand(
        id=id_,  # type: ignore
        username=dto.username,
        fullname=dto.fullname,
        email=dto.email,
        gender=dto.gender,
        role=dto.role,
        password=dto.password,
        is_active=dto.is_active,
        phone_number=dto.phone_number,
        avatar_url=dto.avatar_url,
    )
    handler = UpdateUserHandler(user_repository=repo, instrumentation=instrumentation)
    result = await handler.handle(command)

    if not result:
        raise result.unwrap_error()

    return data_response(UserDTO.from_entity(result.unwrap_value()))


@router.patch('/{id_}')
async def partially_update_user(
    id_: str,
    dto: PartialUpdateUserRequestDTO,
    repo: FromDishka[UserRepositoryABC],
    instrumentation: FromDishka[UpdateUseCaseInstrumentation],
) -> DataResponse[UserDTO]:
    command = PartialUpdateUserCommand(
        id=id_,  # type: ignore
        **dto.model_dump(exclude_unset=True),
    )
    handler = UpdateUserHandler(user_repository=repo, instrumentation=instrumentation)
    result = await handler.handle_partial(command)

    if not result:
        raise result.unwrap_error()

    return data_response(UserDTO.from_entity(result.unwrap_value()))


@router.delete('/{id_}', status_code=status.HTTP_200_OK)
async def delete_user(
    id_: str,
    repo: FromDishka[UserRepositoryABC],
    instrumentation: FromDishka[DeletionUseCaseInstrumentation],
) -> MessageResponse:
    command = DeleteUserCommand(id=id_)  # type: ignore
    handler = DeleteUserHandler(user_repository=repo, instrumentation=instrumentation)
    result = await handler.handle(command)

    if not result:
        raise result.unwrap_error()

    return message_response('User deleted successfully.')
