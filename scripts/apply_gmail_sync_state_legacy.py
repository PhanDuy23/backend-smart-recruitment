"""Apply only the new sync-state table without restamping a legacy database."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import create_async_engine
from core.config import settings
from modules.email_cv.models import GmailSyncState


def apply(connection):
    inspector = inspect(connection)
    if inspector.has_table('gmail_sync_states'):
        actual = {
            column['name'] for column in inspector.get_columns('gmail_sync_states')
        }
        if set(GmailSyncState.__table__.columns.keys()) - actual == {'pending_batch'}:
            connection.execute(
                text('ALTER TABLE gmail_sync_states ADD COLUMN pending_batch TEXT')
            )
            actual.add('pending_batch')
        if actual != set(GmailSyncState.__table__.columns.keys()):
            raise RuntimeError(
                'Partial Gmail sync-state schema; inspect before applying.'
            )
        return
    GmailSyncState.__table__.create(connection)


async def main():
    engine = create_async_engine(settings.database.url.get_secret_value())
    try:
        async with engine.begin() as db:
            before = (
                await db.execute(text('SELECT version_num FROM alembic_version'))
            ).all()
            await db.run_sync(apply)
            after = (
                await db.execute(text('SELECT version_num FROM alembic_version'))
            ).all()
            if before != after:
                raise RuntimeError('Legacy Alembic revision must remain unchanged.')
        print('gmail_sync_states ready; existing data and Alembic revision unchanged.')
    finally:
        await engine.dispose()


if __name__ == '__main__':
    asyncio.run(main())
