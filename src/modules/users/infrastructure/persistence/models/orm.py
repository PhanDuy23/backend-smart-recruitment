from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from core.persistence.orm import AppBase
from modules.users.domain.entities import User
from modules.users.domain.enums import Gender, Role
from shared.utils.validation_types import HashedSecretStr


class BaseModel(AppBase):
    """Module alias for the app-wide ORM base."""

    __abstract__ = True


class UserModel(BaseModel):
    __tablename__ = 'users'

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    username: Mapped[str] = mapped_column(String(15), nullable=False, unique=True)
    fullname: Mapped[str] = mapped_column(String(50), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    password: Mapped[str] = mapped_column(String(255), nullable=False)
    gender: Mapped[Gender] = mapped_column(Enum(Gender), nullable=False)
    role: Mapped[Role] = mapped_column(Enum(Role), nullable=False)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)
    is_verified: Mapped[bool] = mapped_column(nullable=False, default=False)
    avatar_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    phone_number: Mapped[str | None] = mapped_column(String(15), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, default=None
    )

    __table_args__ = (
        Index('uq_users_email_lower', func.lower(email), unique=True),
        Index('uq_users_username_lower', func.lower(username), unique=True),
    )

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
            avatar_url=self.avatar_url,
            phone_number=self.phone_number,
            deleted_at=self.deleted_at.timestamp() if self.deleted_at else None,
            created_at=self.created_at.timestamp(),
            updated_at=self.updated_at.timestamp(),
        )

    @classmethod
    def from_entity(cls, entity: User, password: HashedSecretStr) -> 'UserModel':
        return cls(
            id=entity.id,
            username=entity.username,
            fullname=entity.fullname,
            email=entity.email,
            gender=entity.gender,
            role=entity.role,
            password=password.get_secret_value(),
            is_active=entity.is_active,
            is_verified=entity.is_verified,
            avatar_url=entity.avatar_url,
            phone_number=entity.phone_number,
            deleted_at=(
                datetime.fromtimestamp(entity.deleted_at, tz=timezone.utc)
                if entity.deleted_at
                else None
            ),
        )
