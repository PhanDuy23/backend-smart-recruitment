import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

import modules.cv.infrastructure.persistence.models  # noqa: F401
import modules.users.infrastructure.persistence.models  # noqa: F401
import modules.jobs.models  # noqa: F401
import modules.ai.embed.persistence.entity  # noqa: F401  -- registers CvEmbeddingModel into CvBaseModel.metadata

# ── Load project settings (reads .env automatically) ──────────────────────────
from core.config import settings
from modules.cv.infrastructure.persistence.models.orm import BaseModel as CvBaseModel
from modules.users.infrastructure.persistence.models.orm import (
    BaseModel as UsersBaseModel,
)

# ── Alembic config ─────────────────────────────────────────────────────────────
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Override sqlalchemy.url from .env so alembic.ini value is just a fallback
# asyncpg → psycopg2 for sync Alembic operations (Alembic needs sync driver)
_db_url = settings.database.url.get_secret_value().replace(
    'postgresql+asyncpg', 'postgresql+psycopg2'
)
config.set_main_option('sqlalchemy.url', _db_url)

from modules.email_cv.models import Base as GmailBase
from modules.jobs.models import Base as JobsBase

target_metadata = [UsersBaseModel.metadata, CvBaseModel.metadata, GmailBase.metadata, JobsBase.metadata]


# ── Offline mode ───────────────────────────────────────────────────────────────
def run_migrations_offline() -> None:
    """Generate SQL script without connecting to DB."""
    url = config.get_main_option('sqlalchemy.url')
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={'paramstyle': 'named'},
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


# ── Online mode (async) ────────────────────────────────────────────────────────
def do_run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix='sqlalchemy.',
        poolclass=pool.NullPool,
        # Use asyncpg for the actual async connection
        url=settings.database.url.get_secret_value(),
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
