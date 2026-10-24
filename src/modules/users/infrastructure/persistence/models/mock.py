import time
from uuid import UUID, uuid4

from pydantic import BaseModel, EmailStr, Field

from modules.users.domain.entities import User
from modules.users.domain.enums import Gender, Role
from shared.utils.validation_types import HashedSecretStr


class MockUserModel(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    username: str
    fullname: str
    email: EmailStr
    gender: Gender
    role: Role
    is_active: bool = True
    is_verified: bool = False
    must_change_password: bool = True
    deleted_at: float | None = None
    phone_number: str | None = None
    avatar_url: str | None = None
    password: HashedSecretStr
    created_at: float = Field(default_factory=time.time)
    updated_at: float = Field(default_factory=time.time)

    def to_entity(self) -> User:
        return User(
            id=self.id,
            username=self.username,
            fullname=self.fullname,
            email=self.email,
            gender=self.gender,
            role=self.role,
            is_active=self.is_active,
            is_verified=self.is_verified,
            must_change_password=self.must_change_password,
            deleted_at=self.deleted_at,
            phone_number=self.phone_number,
            avatar_url=self.avatar_url,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, entity: User, password: HashedSecretStr) -> 'MockUserModel':
        return cls(
            id=entity.id,
            username=entity.username,
            fullname=entity.fullname,
            email=entity.email,
            gender=entity.gender,
            role=entity.role,
            is_active=entity.is_active,
            is_verified=entity.is_verified,
            must_change_password=entity.must_change_password,
            deleted_at=entity.deleted_at,
            phone_number=entity.phone_number,
            avatar_url=entity.avatar_url,
            password=password,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )
