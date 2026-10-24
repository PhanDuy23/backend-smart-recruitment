from typing import Self

from pydantic import EmailStr, Field

from modules.users.domain.enums import Gender, Role
from shared.domain.bases.entity import Entity


class User(Entity):
    username: str = Field(min_length=5, max_length=15)
    fullname: str = Field(min_length=5, max_length=50)
    email: EmailStr
    gender: Gender
    role: Role
    is_active: bool = True
    is_verified: bool = False
    must_change_password: bool = True
    avatar_url: str | None = None
    phone_number: str | None = Field(default=None, max_length=15)
    deleted_at: float | None = None  # Unix timestamp, None = not deleted

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    class Builder(Entity.Builder):
        def __init__(self) -> None:
            super().__init__()
            self._username = None
            self._fullname = None
            self._email = None
            self._gender = None
            self._role = None
            self._is_active = True
            self._is_verified = False
            self._must_change_password = True
            self._avatar_url = None
            self._phone_number = None
            self._deleted_at = None

        def with_username(self, username: str) -> Self:
            self._username = username
            return self

        def with_fullname(self, fullname: str) -> Self:
            self._fullname = fullname
            return self

        def with_email(self, email: EmailStr) -> Self:
            self._email = email
            return self

        def with_gender(self, gender: Gender | str) -> Self:
            self._gender = gender
            return self

        def with_role(self, role: Role | str) -> Self:
            self._role = role
            return self

        def with_is_active(self, is_active: bool) -> Self:
            self._is_active = is_active
            return self

        def with_is_verified(self, is_verified: bool) -> Self:
            self._is_verified = is_verified
            return self

        def with_must_change_password(self, must_change_password: bool) -> Self:
            self._must_change_password = must_change_password
            return self

        def with_avatar_url(self, avatar_url: str | None) -> Self:
            self._avatar_url = avatar_url
            return self

        def with_phone_number(self, phone_number: str | None) -> Self:
            self._phone_number = phone_number
            return self

        def with_deleted_at(self, deleted_at: float | None) -> Self:
            self._deleted_at = deleted_at
            return self

        def build(self) -> 'User':
            return User.model_validate(
                {
                    'id': self._id,
                    'username': self._username,
                    'fullname': self._fullname,
                    'email': self._email,
                    'gender': self._gender,
                    'role': self._role,
                    'is_active': self._is_active,
                    'is_verified': self._is_verified,
                    'must_change_password': self._must_change_password,
                    'avatar_url': self._avatar_url,
                    'phone_number': self._phone_number,
                    'deleted_at': self._deleted_at,
                }
            )
