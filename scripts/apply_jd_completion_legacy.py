"""Apply the JD handoff status to the legacy DB; preserve Alembic revision."""

import asyncio
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine
from core.config import settings


def apply(connection):
    constraints = {
        c['name']: c['sqltext']
        for c in inspect(connection).get_check_constraints('job_descriptions')
    }
    current = constraints.get('ck_job_descriptions_jd_status')
    if current is None:
        raise RuntimeError('Expected JD status constraint not found.')
    if 'PENDING_COMPLETION' in current:
        print('PENDING_COMPLETION already supported; no schema change needed.')
        return
    file = (
        Path(__file__).resolve().parents[1]
        / 'migrations/versions/ab98df57ec38_jd_manager_completion.py'
    )
    spec = importlib.util.spec_from_file_location('jd_handoff_migration', file)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()


async def main():
    engine = create_async_engine(
        settings.database.url.get_secret_value(), connect_args={'timeout': 10}
    )
    try:
        async with engine.begin() as connection:
            before = (
                await connection.execute(
                    text('SELECT id, status FROM job_descriptions ORDER BY id')
                )
            ).all()
            revision = (
                (
                    await connection.execute(
                        text('SELECT version_num FROM alembic_version')
                    )
                )
                .scalars()
                .all()
            )
            await connection.run_sync(apply)
            if not before:
                raise RuntimeError('Need an existing JD for rollback verification.')
            for status in (
                'DRAFT',
                'PENDING_COMPLETION',
                'PENDING_HR',
                'PENDING',
                'APPROVED',
                'REJECTED',
                'REQUESTED_CHANGES',
            ):
                transaction = await connection.begin_nested()
                try:
                    await connection.execute(
                        text('UPDATE job_descriptions SET status=:status WHERE id=:id'),
                        {'status': status, 'id': before[0].id},
                    )
                finally:
                    await transaction.rollback()
            transaction = await connection.begin_nested()
            try:
                await connection.execute(
                    text("UPDATE job_descriptions SET status='UNKNOWN' WHERE id=:id"),
                    {'id': before[0].id},
                )
            except IntegrityError:
                pass
            else:
                raise AssertionError('Unknown status must be rejected')
            finally:
                await transaction.rollback()
            assert (
                before
                == (
                    await connection.execute(
                        text('SELECT id, status FROM job_descriptions ORDER BY id')
                    )
                ).all()
            )
            assert (
                revision
                == (
                    await connection.execute(
                        text('SELECT version_num FROM alembic_version')
                    )
                )
                .scalars()
                .all()
            )
        print(
            'Committed. JD states accepted; invalid state rejected. Existing JD data and Alembic revision preserved.'
        )
    finally:
        await engine.dispose()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except Exception as error:
        print('JD status update failed; transaction rolled back:', type(error).__name__)
        sys.exit(1)

