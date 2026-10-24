from pydantic import (
    ConfigDict,
    EmailStr,
    Field,
    StrictBool,
    field_validator,
    model_validator,
)

from modules.users.domain.entities import User
from modules.users.domain.enums import Gender, Role
from shared.presentation.datetime_fields import to_api_datetime
from shared.presentation.dtos import EntityResponseDTO, RequestDTO


class CreateUserRequestDTO(RequestDTO):
    model_config = ConfigDict(populate_by_name=True, extra='forbid')

    username: str = Field(
        min_length=5,
        max_length=15,
        pattern=r'^[A-Za-z0-9_.-]+$',
        description='Unique username; initial password is username + 123456',
    )
    fullname: str = Field(
        min_length=5, max_length=50, description='Full name of the user'
    )
    email: EmailStr = Field(..., description='Email address of the user')
    gender: Gender = Field(..., description='Gender of the user')
    role: Role = Field(..., description='Role of the user')
    phone_number: str | None = Field(
        None, max_length=15, description='Phone number of the user'
    )
    avatar_url: str | None = Field(None, description='Avatar URL of the user')

    @field_validator('username', 'fullname', 'email', mode='before')
    @classmethod
    def normalize_input(cls, value, info):
        if isinstance(value, str):
            value = value.strip()
            if info.field_name == 'email':
                value = value.lower()
        return value


class UpdateUserRequestDTO(CreateUserRequestDTO):
    """Full replacement of profile fields; status/password use separate endpoints."""


class PartialUpdateUserRequestDTO(RequestDTO):
    model_config = ConfigDict(extra='forbid')

    username: str | None = Field(
        None, min_length=5, max_length=15, pattern=r'^[A-Za-z0-9_.-]+$'
    )
    fullname: str | None = Field(None, min_length=5, max_length=50)
    email: EmailStr | None = None
    gender: Gender | None = None
    role: Role | None = None
    phone_number: str | None = Field(None, max_length=15)
    avatar_url: str | None = Field(None, max_length=512)

    @field_validator('username', 'fullname', 'email', mode='before')
    @classmethod
    def normalize_input(cls, value, info):
        if value is None:
            raise ValueError('This field cannot be null.')
        if isinstance(value, str):
            value = value.strip()
            if info.field_name == 'email':
                value = value.lower()
        return value

    @field_validator('gender', 'role')
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError('This field cannot be null.')
        return value

    @model_validator(mode='after')
    def reject_empty(self):
        if not self.model_fields_set:
            raise ValueError('Provide at least one field to update.')
        return self


class UserStatusRequestDTO(RequestDTO):
    model_config = ConfigDict(extra='forbid')
    is_active: StrictBool


class UserDTO(EntityResponseDTO):
    username: str = Field(..., description='Unique username of the user')
    fullname: str = Field(..., description='Full name of the user')
    email: str = Field(..., description='Email address of the user')
    gender: str = Field(..., description='Gender of the user')
    role: str = Field(..., description='Role of the user')
    is_active: bool = Field(..., description='Whether the user account is active')
    is_verified: bool = Field(..., description='Whether the user email is verified')
    must_change_password: bool = Field(
        default=False, description='Whether user is required to change password'
    )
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
            must_change_password=user.must_change_password,
            avatar_url=user.avatar_url,
            phone_number=user.phone_number,
            created_at=to_api_datetime(user.created_at),
            updated_at=to_api_datetime(user.updated_at),
        )
