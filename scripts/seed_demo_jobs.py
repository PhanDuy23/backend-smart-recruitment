"""Seed three sample JDs/sessions using existing HR accounts; safe to rerun."""

import asyncio
import json
import secrets
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from sqlalchemy import MetaData, Table, insert, select, func, update
from sqlalchemy.ext.asyncio import create_async_engine
from core.config import settings
from shared.utils.validation_types import HashedSecretStr


def seed_id(key):
    return uuid5(NAMESPACE_URL, 'smart-recruitment:sample-jobs:' + key)


async def main():
    engine = create_async_engine(settings.database.url.get_secret_value())
    try:
        async with engine.begin() as connection:
            metadata = MetaData()

            def reflect(sync_connection):
                return [
                    Table(name, metadata, autoload_with=sync_connection)
                    for name in ('users', 'job_descriptions', 'recruitment_sessions')
                ]

            users, jobs, sessions = await connection.run_sync(reflect)
            hrs = (
                (
                    await connection.execute(
                        select(users.c.id, users.c.fullname)
                        .where(
                            users.c.role == 'HR',
                            users.c.is_active.is_(True),
                            users.c.deleted_at.is_(None),
                        )
                        .order_by(users.c.created_at, users.c.id)
                    )
                )
                .mappings()
                .all()
            )
            if len(hrs) < 2:
                raise RuntimeError('Need at least two existing active HR accounts.')
            hm_id = seed_id('hm')
            hm = (
                await connection.execute(select(users.c.id).where(users.c.id == hm_id))
            ).scalar_one_or_none()
            if hm is None:
                # No shared/default password: this account is a sample FK owner.
                values = dict(
                    id=hm_id,
                    username='demo_hm_gmail',
                    fullname='Demo Hiring Manager',
                    email='demo.hm.gmail@example.invalid',
                    password=HashedSecretStr(
                        secrets.token_urlsafe(32)
                    ).get_secret_value(),
                    gender='MALE',
                    role='HIRING_MANAGER',
                    is_active=True,
                    is_verified=False,
                    created_at=func.now(),
                    updated_at=func.now(),
                )
                if 'must_change_password' in users.c:
                    values['must_change_password'] = True
                await connection.execute(insert(users).values(**values))
            fixtures = [
                (
                    'BE001',
                    'Backend Developer',
                    'Middle',
                    ['Python', 'FastAPI', 'PostgreSQL'],
                    'Build recruitment APIs, database queries and Gmail integrations.',
                    'At least 2 years of backend development experience.',
                    hrs[0],
                ),
                (
                    'FE001',
                    'Frontend Developer',
                    'Middle',
                    ['React', 'TypeScript', 'Tailwind CSS'],
                    'Build recruitment dashboards, CV review screens and API integrations.',
                    'At least 2 years of React development experience.',
                    hrs[0],
                ),
                (
                    'SALE001',
                    'Sales Executive',
                    'Junior',
                    ['Sales', 'Communication', 'CRM'],
                    'Develop customer relationships and manage the sales pipeline.',
                    'At least 1 year of sales experience.',
                    hrs[1],
                ),
            ]
            output = []
            for code, title, level, skills, description, experience, hr in fixtures:
                jd_id, session_id = seed_id('jd:' + code), seed_id('session:' + code)
                if (
                    await connection.execute(
                        select(jobs.c.id).where(jobs.c.id == jd_id)
                    )
                ).scalar_one_or_none() is None:
                    await connection.execute(
                        insert(jobs).values(
                            id=jd_id,
                            role=title,
                            level=level,
                            skills=skills,
                            description=f'[DEMO {code}] {description}',
                            required_experience=experience,
                            status='APPROVED',
                            created_by=hm_id,
                        )
                    )
                if (
                    await connection.execute(
                        select(sessions.c.id).where(sessions.c.id == session_id)
                    )
                ).scalar_one_or_none() is None:
                    await connection.execute(
                        insert(sessions).values(
                            id=session_id,
                            jd_id=jd_id,
                            hiring_manager_id=hm_id,
                            assigned_hr_id=hr['id'],
                            status='OPEN',
                        )
                    )
                await connection.execute(
                    update(sessions)
                    .where(
                        sessions.c.id == session_id, sessions.c.intake_code.is_(None)
                    )
                    .values(intake_code=code.lower())
                )
                row = (
                    (
                        await connection.execute(
                            select(
                                jobs.c.role,
                                jobs.c.status.label('jd_status'),
                                sessions.c.status.label('session_status'),
                                users.c.fullname.label('assigned_hr'),
                            )
                            .join(sessions, sessions.c.jd_id == jobs.c.id)
                            .join(users, users.c.id == sessions.c.assigned_hr_id)
                            .where(sessions.c.id == session_id)
                        )
                    )
                    .mappings()
                    .one()
                )
                output.append(
                    dict(
                        code=code,
                        jd_id=str(jd_id),
                        session_id=str(session_id),
                        **dict(row),
                    )
                )
        # Only report success after the transaction commits.
        print(json.dumps(output, ensure_ascii=False, indent=2))
    finally:
        await engine.dispose()


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    try:
        asyncio.run(main())
    except Exception as error:
        print(
            'Seed failed; transaction rolled back. Error type: ' + type(error).__name__
        )
        sys.exit(1)
