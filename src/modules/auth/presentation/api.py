from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.exceptions import RequestValidationError
from pydantic import (
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)

from modules.auth.application.login import (
    AccountDisabledError,
    InvalidCredentialsError,
    LoginHandler,
)
from modules.auth.application.change_password import (
    ChangePasswordHandler,
    IncorrectCurrentPasswordError,
    PasswordChangeUnavailableError,
)
from modules.auth.presentation.dependencies import get_current_user, unauthorized
from modules.users.domain.entities import User
from modules.auth.infrastructure.tokens import (
    AccessTokenService,
    TokenConfigurationError,
)
from modules.users.presentation.dtos import UserDTO
from shared.presentation.dtos import RequestDTO
from shared.presentation.responses import (
    DataResponse,
    MessageResponse,
    data_response,
    message_response,
)


class LoginRequestDTO(RequestDTO):
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=72)

    @field_validator('password')
    @classmethod
    def check_password_bytes(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value().encode('utf-8')) > 72:
            raise ValueError('Password exceeds 72 UTF-8 bytes.')
        return value


class LoginResponseDTO(RequestDTO):
    access_token: str
    token_type: str = 'bearer'
    expires_in: int
    user: UserDTO


class ChangePasswordRequestDTO(RequestDTO):
    model_config = ConfigDict(extra='forbid')

    current_password: SecretStr = Field(min_length=1, max_length=72)
    new_password: SecretStr = Field(min_length=8, max_length=72)
    confirm_password: SecretStr = Field(min_length=8, max_length=72)

    @field_validator('current_password', 'new_password', 'confirm_password')
    @classmethod
    def check_password_bytes(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value().encode('utf-8')) > 72:
            raise ValueError('Password exceeds 72 UTF-8 bytes.')
        return value

    @model_validator(mode='after')
    def check_new_password(self):
        new_password = self.new_password.get_secret_value()
        if not new_password.strip():
            raise ValueError('Password cannot contain only whitespace.')
        if new_password != self.confirm_password.get_secret_value():
            raise ValueError('Password confirmation does not match.')
        if new_password == self.current_password.get_secret_value():
            raise ValueError('New password must differ from current password.')
        return self


class AuthRoute(DishkaRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def handle(request):
            try:
                return await original(request)
            except RequestValidationError as error:
                # Shared validation responses include inputs; never echo passwords.
                errors = error.errors()
                first_error = errors[0] if errors else {}
                msg = first_error.get('msg', 'Invalid authentication input.')
                clean_msg = msg.removeprefix('Value error, ')
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=clean_msg,
                ) from error

        return handle


router = APIRouter(prefix='/auth', tags=['auth'], route_class=AuthRoute)


@router.post('/login')
async def login(
    dto: LoginRequestDTO,
    response: Response,
    handler: FromDishka[LoginHandler],
    tokens: FromDishka[AccessTokenService],
) -> DataResponse[LoginResponseDTO]:
    try:
        tokens.ensure_configured()
        user = await handler.handle(str(dto.email), dto.password)
        token, expires_in = tokens.issue(user)
    except InvalidCredentialsError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Invalid email or password.',
            headers={'WWW-Authenticate': 'Bearer'},
        ) from error
    except AccountDisabledError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Account has been disabled. Please contact the administrator.',
        ) from error
    except TokenConfigurationError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail='Authentication is not configured.',
        ) from error
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Pragma'] = 'no-cache'
    return data_response(
        LoginResponseDTO(
            access_token=token,
            expires_in=expires_in,
            user=UserDTO.from_entity(user),
        )
    )


@router.get('/me')
async def me(
    response: Response,
    user: Annotated[User, Depends(get_current_user)],
) -> DataResponse[UserDTO]:
    response.headers['Cache-Control'] = 'no-store'
    return data_response(UserDTO.from_entity(user))


@router.post('/change-password')
async def change_password(
    dto: ChangePasswordRequestDTO,
    response: Response,
    user: Annotated[User, Depends(get_current_user)],
    handler: FromDishka[ChangePasswordHandler],
) -> MessageResponse:
    try:
        await handler.handle(user.id, dto.current_password, dto.new_password)
    except IncorrectCurrentPasswordError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Current password is incorrect.',
        ) from error
    except PasswordChangeUnavailableError as error:
        raise unauthorized() from error
    response.headers['Cache-Control'] = 'no-store'
    return message_response('Password changed successfully.')
