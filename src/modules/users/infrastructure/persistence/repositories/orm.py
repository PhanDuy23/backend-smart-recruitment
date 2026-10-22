from uuid import UUID

from sqlactive import DBConnection
from sqlalchemy import func, or_, select, text
from datetime import UTC, datetime
from modules.users.domain.enums import Role
from modules.users.domain.management import check_management
from modules.users.domain.exceptions import UserNotFoundError, UserManagementError
from sqlalchemy.exc import IntegrityError

from modules.users.domain.entities import User
from modules.users.domain.queries import UserListQuery
from modules.users.domain.exceptions import UserAlreadyExistsError
from modules.users.domain.interfaces.repositories import (
    UserRepositoryABC,
)
from modules.users.infrastructure.persistence.models.orm import (
    UserModel,
)
from shared.utils.validation_types import HashedSecretStr


class SQLiteUserRepository(UserRepositoryABC):
    async def manage(
        self, actor_id: UUID, user_id: UUID, changes: dict, *, delete: bool = False
    ) -> User:
        allowed = {
            'username',
            'fullname',
            'email',
            'gender',
            'role',
            'phone_number',
            'avatar_url',
            'is_active',
        }
        if not changes.keys() <= allowed:
            raise UserManagementError('Unsupported account fields.', status=422)
        try:
            async with self._conn.async_sessionmaker() as session, session.begin():
                if session.bind.dialect.name == 'postgresql':
                    await session.execute(text("SET LOCAL lock_timeout = '15s'"))
                    await session.execute(
                        text('LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE')
                    )
                elif session.bind.dialect.name == 'sqlite':
                    await session.execute(text('BEGIN IMMEDIATE'))
                actor = await session.get(UserModel, actor_id)
                target = await session.get(UserModel, user_id)
                if actor is None:
                    raise UserManagementError(
                        'Administrator permission required.', status=403
                    )
                if target is None or (target.deleted_at is not None and not delete):
                    raise UserNotFoundError(user_id)
                admins = await session.scalar(
                    select(func.count())
                    .select_from(UserModel)
                    .where(
                        UserModel.role == Role.ADMIN,
                        UserModel.is_active.is_(True),
                        UserModel.deleted_at.is_(None),
                    )
                )
                check_management(
                    actor.to_entity(), target.to_entity(), changes, delete, admins or 0
                )
                if delete:
                    result = target.to_entity()
                    await session.delete(target)
                    await session.flush()
                    return result
                updated = User.model_validate(
                    {**target.to_entity().model_dump(), **changes}
                )
                if 'username' in changes or 'email' in changes:
                    duplicate = await session.scalar(
                        select(UserModel.id)
                        .where(
                            UserModel.id != user_id,
                            or_(
                                func.lower(UserModel.username)
                                == updated.username.lower(),
                                func.lower(UserModel.email)
                                == str(updated.email).lower(),
                            ),
                        )
                        .limit(1)
                    )
                    if duplicate is not None:
                        raise UserAlreadyExistsError
                old_email = str(target.email)
                for field in changes:
                    setattr(target, field, getattr(updated, field))
                if 'email' in changes and str(updated.email) != old_email:
                    target.is_verified = False
                target.updated_at = datetime.now(UTC)
                await session.flush()
                await session.refresh(target)
                result = target.to_entity()
            return result
        except IntegrityError as error:
            if delete:
                raise UserManagementError(
                    'Cannot delete an account referenced by other records.'
                ) from None
            if getattr(error.orig, 'sqlstate', None) == '23505' or getattr(
                error.orig, 'sqlite_errorcode', None
            ) in (1555, 2067):
                raise UserAlreadyExistsError from None
            raise

    def __init__(self, conn: DBConnection) -> None:
        self._conn = conn
        self._session = conn.async_scoped_session

    async def get_by_id(self, id_: UUID) -> User | None:
        async with self._conn.async_sessionmaker() as session:
            user = await session.scalar(select(UserModel).where(UserModel.id == id_))
            return user.to_entity() if user else None

    async def list_paginated(self, query: UserListQuery) -> tuple[list[User], int]:
        filters = [UserModel.deleted_at.is_(None)]
        if query.role is not None:
            filters.append(UserModel.role == query.role)
        if query.is_active is not None:
            filters.append(UserModel.is_active == query.is_active)
        if query.search:
            escaped = (
                query.search.replace('\\', '\\\\')
                .replace('%', '\\%')
                .replace('_', '\\_')
            )
            filters.append(
                or_(
                    *(
                        column.ilike(f'%{escaped}%', escape='\\')
                        for column in (
                            UserModel.username,
                            UserModel.fullname,
                            UserModel.email,
                        )
                    )
                )
            )
        column = getattr(UserModel, query.sort_by)
        order = column.desc() if query.sort_order == 'desc' else column.asc()
        async with self._conn.async_sessionmaker() as session:
            total = await session.scalar(
                select(func.count()).select_from(UserModel).where(*filters)
            )
            rows = await session.scalars(
                select(UserModel)
                .where(*filters)
                .order_by(order, UserModel.id.asc())
                .offset((query.page - 1) * query.page_size)
                .limit(query.page_size)
            )
            return [row.to_entity() for row in rows], total or 0

    async def create(self, user: User, password: HashedSecretStr) -> User:
        model = UserModel.from_entity(user, password)
        try:
            async with self._conn.async_sessionmaker() as session, session.begin():
                existing = await session.scalar(
                    select(UserModel.id)
                    .where(
                        or_(
                            func.lower(UserModel.email) == str(user.email).lower(),
                            func.lower(UserModel.username) == user.username.lower(),
                        )
                    )
                    .limit(1)
                )
                if existing is not None:
                    raise UserAlreadyExistsError
                session.add(model)
                await session.flush()
                await session.refresh(model)
                created = model.to_entity()
            return created
        except IntegrityError as error:
            if getattr(error.orig, 'sqlstate', None) == '23505' or getattr(
                error.orig, 'sqlite_errorcode', None
            ) in (1555, 2067):
                raise UserAlreadyExistsError from None
            raise
