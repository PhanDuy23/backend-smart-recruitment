"""Create jd_embeddings on legacy DBs without changing alembic_version."""

import asyncio
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import create_async_engine

from core.config import settings


def apply(connection) -> None:
    if inspect(connection).has_table('jd_embeddings'):
        print('jd_embeddings already exists; migration not reapplied.')
        return
    file = (
        Path(__file__).resolve().parents[1]
        / 'migrations/versions/f8a2c91d4e03_jd_embeddings.py'
    )
    spec = importlib.util.spec_from_file_location('jd_embeddings_migration', file)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()
    print('jd_embeddings table created. Alembic revision unchanged.')


async def main() -> None:
    engine = create_async_engine(settings.database.url.get_secret_value())
    try:
        async with engine.begin() as connection:
            await connection.run_sync(apply)
    finally:
        await engine.dispose()


if __name__ == '__main__':
    asyncio.run(main())
