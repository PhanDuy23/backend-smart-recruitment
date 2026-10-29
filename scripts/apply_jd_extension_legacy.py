"""Apply JD extension to legacy DB without changing its unknown Alembic revision."""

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
    inspector = inspect(connection)
    expected = {
        'job_descriptions': {
            'benefits',
            'employment_type',
            'work_location',
            'work_mode',
            'min_experience_months',
        },
        'recruitment_sessions': {'headcount', 'salary_min', 'salary_max', 'currency'},
    }
    present = [
        column in {c['name'] for c in inspector.get_columns(table)}
        for table, columns in expected.items()
        for column in columns
    ]
    present.append(inspector.has_table('jd_approval_events'))
    if all(present):
        print('JD extension already exists; checking schema/data.')
        return
    if any(present):
        raise RuntimeError(
            'Partial JD extension detected; inspect schema before retrying.'
        )
    spec = importlib.util.spec_from_file_location(
        'jd_extension',
        Path(__file__).resolve().parents[1]
        / 'migrations/versions/ef76bd35ca16_extend_jd_and_approvals.py',
    )
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()


async def verify(connection):
    invalid = [
        'UPDATE job_descriptions SET status = NULL WHERE id = (SELECT id FROM job_descriptions LIMIT 1)',
        "UPDATE job_descriptions SET status = 'UNKNOWN' WHERE id = (SELECT id FROM job_descriptions LIMIT 1)",
        'UPDATE job_descriptions SET min_experience_months = -1 WHERE id = (SELECT id FROM job_descriptions LIMIT 1)',
        "UPDATE job_descriptions SET work_mode = 'UNKNOWN' WHERE id = (SELECT id FROM job_descriptions LIMIT 1)",
        'UPDATE recruitment_sessions SET headcount = 0 WHERE id = (SELECT id FROM recruitment_sessions LIMIT 1)',
        "UPDATE recruitment_sessions SET salary_min = -1, currency = 'VND' WHERE id = (SELECT id FROM recruitment_sessions LIMIT 1)",
        "UPDATE recruitment_sessions SET salary_min = 20, salary_max = 10, currency = 'VND' WHERE id = (SELECT id FROM recruitment_sessions LIMIT 1)",
        'UPDATE recruitment_sessions SET salary_min = 10, currency = NULL WHERE id = (SELECT id FROM recruitment_sessions LIMIT 1)',
    ]
    for statement in invalid:
        transaction = await connection.begin_nested()
        try:
            await connection.execute(text(statement))
        except IntegrityError:
            pass
        else:
            raise AssertionError('Expected constraint rejection')
        finally:
            await transaction.rollback()
    transaction = await connection.begin_nested()
    try:
        await connection.execute(
            text(
                "UPDATE job_descriptions SET status='REQUESTED_CHANGES', min_experience_months=24, work_mode='HYBRID', employment_type='FULL_TIME'"
            )
        )
        await connection.execute(
            text(
                "UPDATE recruitment_sessions SET headcount=2, salary_min=100, salary_max=200, currency='VND'"
            )
        )
        await connection.execute(
            text(
                "INSERT INTO jd_approval_events (jd_id,actor_id,action,reason) SELECT id,created_by,'SUBMITTED','Rollback verification only' FROM job_descriptions LIMIT 1"
            )
        )
    finally:
        await transaction.rollback()
    print(
        'Verified 8 constraint failures and valid JD/session/history writes using rollback.'
    )


async def main():
    engine = create_async_engine(
        settings.database.url.get_secret_value(), connect_args={'timeout': 10}
    )
    try:
        async with engine.begin() as connection:
            revision = (
                (
                    await connection.execute(
                        text('SELECT version_num FROM alembic_version')
                    )
                )
                .scalars()
                .all()
            )
            counts = [
                (
                    await connection.execute(text('SELECT count(*) FROM ' + table))
                ).scalar_one()
                for table in ('job_descriptions', 'recruitment_sessions')
            ]
            if not all(counts):
                raise RuntimeError(
                    'Need existing JD/session rows for rollback validation.'
                )
            await connection.run_sync(apply)
            await verify(connection)
            after = [
                (
                    await connection.execute(text('SELECT count(*) FROM ' + table))
                ).scalar_one()
                for table in ('job_descriptions', 'recruitment_sessions')
            ]
            assert counts == after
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
            'Committed JD extension. Existing JD/session counts preserved; Alembic revision unchanged.'
        )
    finally:
        await engine.dispose()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except Exception as error:
        print('JD extension failed; transaction rolled back:', type(error).__name__)
        sys.exit(1)
