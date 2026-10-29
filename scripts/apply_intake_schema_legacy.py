"""Apply only the intake migration on the legacy DB; never stamp its revision."""

import asyncio
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import create_async_engine
from core.config import settings


def apply(connection):
    inspector = inspect(connection)
    expected = {
        'recruitment_sessions': {'intake_code'},
        'gmail_cv_imports': {
            'recruitment_session_id',
            'recipient_addresses',
            'intake_status',
            'routing_reason',
        },
    }
    present = [
        name in {c['name'] for c in inspector.get_columns(table)}
        for table, names in expected.items()
        for name in names
    ]
    if all(present):
        print('Intake columns already exist; migration not reapplied.')
        return
    if any(present):
        raise RuntimeError(
            'Partial intake schema detected; manual inspection required.'
        )
    file = (
        Path(__file__).resolve().parents[1]
        / 'migrations/versions/cd54fb13a894_gmail_intake_routing.py'
    )
    spec = importlib.util.spec_from_file_location('intake_migration', file)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()


def apply_reviews(connection):
    if inspect(connection).has_table('gmail_intake_events'):
        if 'ix_gmail_cv_imports_cv_id' not in {
            i['name'] for i in inspect(connection).get_indexes('gmail_cv_imports')
        }:
            with Operations.context(MigrationContext.configure(connection)):
                from alembic import op

                op.create_index(
                    'ix_gmail_cv_imports_cv_id', 'gmail_cv_imports', ['cv_id']
                )
        print('Review history table already exists.')
        return
    file = (
        Path(__file__).resolve().parents[1]
        / 'migrations/versions/de65ac24b905_gmail_intake_reviews.py'
    )
    spec = importlib.util.spec_from_file_location('review_migration', file)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()


async def main():
    engine = create_async_engine(settings.database.url.get_secret_value())
    try:
        async with engine.begin() as connection:
            before = (
                (
                    await connection.execute(
                        text('SELECT version_num FROM alembic_version')
                    )
                )
                .scalars()
                .all()
            )
            await connection.run_sync(apply)
            await connection.run_sync(apply_reviews)
            after = (
                (
                    await connection.execute(
                        text('SELECT version_num FROM alembic_version')
                    )
                )
                .scalars()
                .all()
            )
            assert before == after
        print('Intake schema committed; Alembic revision unchanged.')
    finally:
        await engine.dispose()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except Exception as error:
        print(
            'Migration failed; transaction rolled back. Error type: '
            + type(error).__name__
        )
        sys.exit(1)
