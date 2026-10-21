"""Interactively bootstrap the first administrator without starting the API."""

# CLI output is intentional.
# ruff: noqa: T201

import argparse
import asyncio
import getpass
import sys
import warnings
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / 'src'))

from pydantic import ValidationError
from sqlalchemy import func, insert, or_, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from core.config import Settings
from modules.users.domain.entities import User
from modules.users.domain.enums import Gender, Role
from modules.users.infrastructure.persistence.models.orm import UserModel
from shared.utils.validation_types import HashedSecretStr


class AdminBootstrapError(Exception):
    """An expected refusal to create the initial administrator."""


def validate_password(password: str, confirmation: str) -> HashedSecretStr:
    if password != confirmation:
        raise AdminBootstrapError('Passwords do not match.')
    if len(password) < 8 or len(password.encode('utf-8')) > 72:
        raise AdminBootstrapError(
            'Password must have at least 8 characters and at most 72 UTF-8 bytes.'
        )
    if not password.strip():
        raise AdminBootstrapError('Password cannot contain only whitespace.')
    return HashedSecretStr(password)


async def create_initial_admin(
    engine: AsyncEngine,
    user: User,
    password: HashedSecretStr,
) -> None:
    if user.role != Role.ADMIN or not user.is_active or user.deleted_at is not None:
        raise AdminBootstrapError('Bootstrap requires an active administrator.')

    table = UserModel.__table__
    async with engine.begin() as connection:
        # Serialize concurrent bootstrap attempts, including different emails.
        if connection.dialect.name == 'postgresql':
            await connection.execute(text("SET LOCAL lock_timeout = '15s'"))
            await connection.execute(
                text('LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE')
            )
        elif connection.dialect.name == 'sqlite':
            await connection.execute(text('BEGIN IMMEDIATE'))
        else:
            raise AdminBootstrapError('Bootstrap supports PostgreSQL and SQLite only.')

        existing_admin = await connection.scalar(
            select(table.c.id).where(table.c.role == Role.ADMIN).limit(1)
        )
        if existing_admin is not None:
            raise AdminBootstrapError(
                'An administrator already exists (including locked/deleted accounts). '
                'No account was created or changed.'
            )
        duplicate = await connection.scalar(
            select(table.c.id)
            .where(
                or_(
                    func.lower(table.c.email) == str(user.email).lower(),
                    func.lower(table.c.username) == user.username.lower(),
                )
            )
            .limit(1)
        )
        if duplicate is not None:
            raise AdminBootstrapError(
                'Email or username already exists. No account was changed.'
            )

        model = UserModel.from_entity(user, password)
        await connection.execute(
            insert(table).values(
                id=model.id,
                username=model.username,
                fullname=model.fullname,
                email=model.email,
                password=model.password,
                gender=model.gender,
                role=model.role,
                is_active=model.is_active,
                is_verified=model.is_verified,
            )
        )


def main() -> int:
    parser = argparse.ArgumentParser(
        description='Create the first ATS administrator interactively.'
    )
    parser.parse_args()
    engine = None
    try:
        # Use this backend's .env regardless of the invoking directory.
        settings = Settings(_env_file=PROJECT_ROOT / '.env')
        user = User(
            email=input('Admin email: ').strip().lower(),
            username=input('Username (5-15 characters): ').strip(),
            fullname=input('Full name (5-50 characters): ').strip(),
            gender=Gender(input('Gender (male/female): ').strip().lower()),
            role=Role.ADMIN,
        )
        with warnings.catch_warnings():
            # Refuse terminals that cannot hide password input.
            warnings.simplefilter('error', getpass.GetPassWarning)
            password = validate_password(
                getpass.getpass('Password: '),
                getpass.getpass('Confirm password: '),
            )
        engine = create_async_engine(
            settings.database.url.get_secret_value(), echo=False
        )
        asyncio.run(_run(engine, user, password))
    except ValidationError as error:
        fields = ', '.join('.'.join(map(str, item['loc'])) for item in error.errors())
        print(f'Invalid input/configuration: {fields}.', file=sys.stderr)
        return 1
    except AdminBootstrapError as error:
        print(str(error), file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print('\nCancelled. No bootstrap operation completed.', file=sys.stderr)
        return 1
    except getpass.GetPassWarning:
        print(
            'Use an interactive terminal that supports hidden password input.',
            file=sys.stderr,
        )
        return 1
    except IntegrityError:
        print(
            'Account conflicts with existing data. No account was changed.',
            file=sys.stderr,
        )
        return 1
    except (SQLAlchemyError, OSError):
        print(
            'Database operation failed. Check connection settings and schema migrations.',
            file=sys.stderr,
        )
        return 1
    except ValueError:
        print('Invalid input. Gender must be male or female.', file=sys.stderr)
        return 1
    print('Initial administrator created successfully.')
    return 0


async def _run(engine: AsyncEngine, user: User, password: HashedSecretStr) -> None:
    try:
        await create_initial_admin(engine, user, password)
    finally:
        await engine.dispose()


if __name__ == '__main__':
    raise SystemExit(main())
