"""Apply HR Manager JD schema only; keep legacy Alembic revision unchanged."""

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
    columns = {c['name'] for c in inspector.get_columns('job_descriptions')}
    fields = {'contact_email', 'contact_phone', 'application_instructions'}
    states = {
        c['name']: c['sqltext']
        for c in inspector.get_check_constraints('job_descriptions')
    }
    actions = {
        c['name']: c['sqltext']
        for c in inspector.get_check_constraints('jd_approval_events')
    }
    status_ready = "'COMPLETED'" in states.get('ck_job_descriptions_jd_status', '')
    action_ready = all(
        action in actions.get('ck_jd_approval_events_approval_action', '')
        for action in ('RECRUITMENT_INFO_UPDATED', 'COMPLETED')
    )
    if fields <= columns and status_ready and action_ready:
        print('HR Manager JD schema already applied.')
        return
    if fields & columns or status_ready or action_ready:
        raise RuntimeError('Partial schema detected; inspect before retrying.')
    spec = importlib.util.spec_from_file_location(
        'jd_recruitment_completion',
        Path(__file__).resolve().parents[1]
        / 'migrations/versions/bc09ea68fd49_jd_recruitment_completion.py',
    )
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
                    text('SELECT id,status FROM job_descriptions ORDER BY id')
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
                raise RuntimeError('Need a JD for rollback verification.')
            transaction = await connection.begin_nested()
            try:
                await connection.execute(
                    text(
                        "UPDATE job_descriptions SET status='COMPLETED',contact_email='recruitment@example.invalid',contact_phone='+84 900 000 000',application_instructions='Send your CV by email' WHERE id=:id"
                    ),
                    {'id': before[0].id},
                )
                for action in ('RECRUITMENT_INFO_UPDATED', 'COMPLETED'):
                    await connection.execute(
                        text(
                            'INSERT INTO jd_approval_events(jd_id,actor_id,action) SELECT id,created_by,:action FROM job_descriptions WHERE id=:id'
                        ),
                        {'id': before[0].id, 'action': action},
                    )
            finally:
                await transaction.rollback()
            for statement in (
                "UPDATE job_descriptions SET status='INVALID_STATUS' WHERE id=:id",
                "INSERT INTO jd_approval_events(jd_id,actor_id,action) SELECT id,created_by,'INVALID_ACTION' FROM job_descriptions WHERE id=:id",
            ):
                transaction = await connection.begin_nested()
                try:
                    await connection.execute(text(statement), {'id': before[0].id})
                except IntegrityError:
                    pass
                else:
                    raise AssertionError('Invalid status/action not rejected')
                finally:
                    await transaction.rollback()
            assert (
                before
                == (
                    await connection.execute(
                        text('SELECT id,status FROM job_descriptions ORDER BY id')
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
            'Committed: 3 nullable JD fields, COMPLETED status, 2 history actions. Valid/invalid writes verified with rollback; existing JDs/revision preserved.'
        )
    finally:
        await engine.dispose()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except Exception as error:
        print('Schema update failed; rolled back:', type(error).__name__)
        sys.exit(1)
