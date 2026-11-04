"""Apply candidate mail schema only; preserve legacy Alembic revision/data."""

import asyncio
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from core.config import settings
from sqlalchemy.ext.asyncio import create_async_engine
from alembic.migration import MigrationContext
from alembic.operations import Operations


def apply(connection):
    path = (
        Path(__file__).resolve().parents[1]
        / 'migrations/versions/d02ca45ef678_candidate_emails.py'
    )
    spec = importlib.util.spec_from_file_location('candidate_email_migration', path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()


async def main():
    engine = create_async_engine(settings.database.url.get_secret_value())
    try:
        async with engine.begin() as connection:
            await connection.run_sync(apply)
        print(
            'Candidate mail schema ready; no screening decisions or emails created. Alembic revision unchanged.'
        )
    finally:
        await engine.dispose()


if __name__ == '__main__':
    asyncio.run(main())
