from pydantic import EmailStr, Field

from modules.users.domain.entities import User
from modules.users.domain.enums import Gender, Role
from shared.presentation.datetime_fields import to_api_datetime
from shared.presentation.dtos import EntityResponseDTO, RequestDTO
from shared.utils.validation_types import HashedSecretStr


class CreateUserRequestDTO(RequestDTO):
    username: str = Field(..., description='Unique username of the user')
    fullname: str = Field(..., description='Full name of the user')
    email: EmailStr = Field(..., description='Email address of the user')
    gender: Gender = Field(..., description='Gender of the user')
    role: Role = Field(..., description='Role of the user')
    password: HashedSecretStr = Field(
        ..., min_length=8, max_length=80, description='Password of the user'
    )
    phone_number: str | None = Field(None, max_length=15, description='Phone number of the user')
    avatar_url: str | None = Field(None, description='Avatar URL of the user')


class UpdateUserRequestDTO(RequestDTO):
    username: str = Field(..., description='Unique username of the user')
    fullname: str = Field(..., description='Full name of the user')
    email: EmailStr = Field(..., description='Email address of the user')
    gender: Gender = Field(..., description='Gender of the user')
    role: Role = Field(..., description='Role of the user')
    password: HashedSecretStr | None = Field(
        None, min_length=8, max_length=80, description='Password of the user'
    )
    is_active: bool = Field(True, description='Whether the user account is active')
    phone_number: str | None = Field(None, max_length=15, description='Phone number of the user')
    avatar_url: str | None = Field(None, description='Avatar URL of the user')


class PartialUpdateUserRequestDTO(RequestDTO):
    username: str | None = Field(None, description='Unique username of the user')
    fullname: str | None = Field(None, description='Full name of the user')
    email: EmailStr | None = Field(None, description='Email address of the user')
    gender: Gender | None = Field(None, description='Gender of the user')
    role: Role | None = Field(None, description='Role of the user')
    password: HashedSecretStr | None = Field(
        None, min_length=8, max_length=80, description='Password of the user'
    )
    is_active: bool | None = Field(None, description='Whether the user account is active')
    phone_number: str | None = Field(None, max_length=15, description='Phone number of the user')
    avatar_url: str | None = Field(None, description='Avatar URL of the user')


class UserDTO(EntityResponseDTO):
    username: str = Field(..., description='Unique username of the user')
    fullname: str = Field(..., description='Full name of the user')
    email: str = Field(..., description='Email address of the user')
    gender: str = Field(..., description='Gender of the user')
    role: str = Field(..., description='Role of the user')
    is_active: bool = Field(..., description='Whether the user account is active')
    is_verified: bool = Field(..., description='Whether the user email is verified')
    avatar_url: str | None = Field(None, description='Avatar URL of the user')
    phone_number: str | None = Field(None, description='Phone number of the user')

    @classmethod
    def from_entity(cls, user: User) -> 'UserDTO':
        return cls(
            id=str(user.id),
            username=user.username,
            fullname=user.fullname,
            email=user.email,
            gender=user.gender.value,
            role=user.role.value,
            is_active=user.is_active,
            is_verified=user.is_verified,
            avatar_url=user.avatar_url,
            phone_number=user.phone_number,
            created_at=to_api_datetime(user.created_at),
            updated_at=to_api_datetime(user.updated_at),
        )
