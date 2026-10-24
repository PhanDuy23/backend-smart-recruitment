from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlactive import ActiveRecordBaseModel
from sqlalchemy import DateTime, Enum, Index, MetaData, String, func
from sqlalchemy.orm import Mapped, mapped_column

from modules.users.domain.entities import User
from modules.users.domain.enums import Gender, Role
from shared.utils.validation_types import HashedSecretStr

# Naming convention ensures all constraints get predictable names
# so Alembic can generate correct drop_constraint() in downgrade()
_naming_convention = {
    'ix': 'ix_%(column_0_label)s',
    'uq': 'uq_%(table_name)s_%(column_0_name)s',
    'ck': 'ck_%(table_name)s_%(constraint_name)s',
    'fk': 'fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s',
    'pk': 'pk_%(table_name)s',
}


class BaseModel(ActiveRecordBaseModel):
    __abstract__ = True
    metadata = MetaData(naming_convention=_naming_convention)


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
    must_change_password: Mapped[bool] = mapped_column(nullable=False, default=True)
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
            must_change_password=self.must_change_password,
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
            must_change_password=entity.must_change_password,
            avatar_url=entity.avatar_url,
            phone_number=entity.phone_number,
            deleted_at=(
                datetime.fromtimestamp(entity.deleted_at, tz=timezone.utc)
                if entity.deleted_at
                else None
            ),
        )
