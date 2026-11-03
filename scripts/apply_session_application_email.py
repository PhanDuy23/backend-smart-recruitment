"""Apply/backfill session application emails without changing a legacy revision."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import create_async_engine
from core.config import settings
from modules.jobs.application_email import build_application_email


def schema(connection):
    columns = {
        c['name'] for c in inspect(connection).get_columns('recruitment_sessions')
    }
    if 'application_email' not in columns:
        connection.execute(
            text(
                'ALTER TABLE recruitment_sessions ADD COLUMN application_email VARCHAR(255)'
            )
        )
    connection.execute(
        text(
            'CREATE UNIQUE INDEX IF NOT EXISTS uq_recruitment_sessions_application_email ON recruitment_sessions (application_email)'
        )
    )


async def main():
    engine = create_async_engine(settings.database.url.get_secret_value())
    try:
        async with engine.begin() as connection:
            await connection.run_sync(schema)
            rows = (
                await connection.execute(
                    text(
                        'SELECT id,intake_code FROM recruitment_sessions WHERE application_email IS NULL ORDER BY id FOR UPDATE'
                    )
                )
            ).all()
            count = 0
            for identity, existing_code in rows:
                code = existing_code or 'cv-' + identity.hex
                address = build_application_email(settings.gmail.mailbox, code)
                await connection.execute(
                    text(
                        'UPDATE recruitment_sessions SET intake_code=:code,application_email=:email WHERE id=:id'
                    ),
                    {'code': code, 'email': address, 'id': identity},
                )
                count += 1
            print(
                f'Application email schema ready; backfilled {count} sessions. Existing codes and emails preserved; Alembic revision unchanged.'
            )
    finally:
        await engine.dispose()


if __name__ == '__main__':
    asyncio.run(main())
