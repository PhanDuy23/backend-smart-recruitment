"""Build a linked process-intelligence demo on the disposable local PostgreSQL cluster."""

import argparse
from datetime import UTC, datetime, timedelta
from pathlib import Path
from random import Random
from uuid import NAMESPACE_URL, uuid5

import psycopg2
from sqlalchemy import create_engine
from alembic.migration import MigrationContext
from alembic.operations import Operations
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
DATABASE = 'pi_recruitment_demo'
CONNECTION = dict(host='127.0.0.1', port=55439, user='pi_test')
AS_OF = datetime(2026, 12, 11, 9, tzinfo=UTC)


def uid(key):
    return str(uuid5(NAMESPACE_URL, 'smart-recruitment/synthetic/v1/' + key))


def build(*, investigation: bool = False):
    database = 'pi_investigation_demo' if investigation else DATABASE
    admin = psycopg2.connect(dbname='postgres', **CONNECTION)
    try:
        admin.autocommit = True
        with admin.cursor() as cursor:
            cursor.execute('SELECT 1 FROM pg_database WHERE datname=%s', (database,))
            if not cursor.fetchone():
                cursor.execute('CREATE DATABASE ' + database)
    finally:
        admin.close()

    engine = create_engine(f'postgresql+psycopg2://pi_test@127.0.0.1:55439/{database}')
    rng = Random(42)
    with engine.begin() as conn:
        sql = conn.exec_driver_sql
        sql('select pg_advisory_xact_lock(628310)')
        if sql("select to_regclass('public.demo_manifest')").scalar():
            sql(
                'ALTER TABLE job_descriptions ADD COLUMN IF NOT EXISTS role text GENERATED ALWAYS AS (title) STORED'
            )
            sql('ALTER TABLE cvs ADD COLUMN IF NOT EXISTS deleted_at timestamptz')
            print('Dataset already committed')
            return
        fixture = ROOT / 'tests/process_intelligence/synthetic.sql'
        sql(fixture.read_text().split('INSERT INTO recruitment_sessions')[0])
        sql("""
        CREATE TABLE demo_manifest(version int PRIMARY KEY, as_of timestamptz NOT NULL);
        CREATE TABLE users(id uuid PRIMARY KEY, display_name text, role text);
        CREATE TABLE job_descriptions(id uuid PRIMARY KEY, title text, created_by uuid REFERENCES users);
        CREATE TABLE candidates(id uuid PRIMARY KEY, name text, email text UNIQUE);
        ALTER TABLE recruitment_sessions ADD scenario text, ADD FOREIGN KEY(jd_id) REFERENCES job_descriptions,
          ADD FOREIGN KEY(assigned_hr_id) REFERENCES users;
        ALTER TABLE cvs ADD candidate_id uuid REFERENCES candidates, ADD UNIQUE(id,recruitment_session_id),
          ADD FOREIGN KEY(recruitment_session_id) REFERENCES recruitment_sessions;
        ALTER TABLE gmail_cv_imports ADD FOREIGN KEY(cv_id,recruitment_session_id) REFERENCES cvs(id,recruitment_session_id),
          ADD UNIQUE(id,recruitment_session_id), ADD UNIQUE(id,cv_id,recruitment_session_id);
        ALTER TABLE gmail_intake_events ADD FOREIGN KEY(import_id,session_id) REFERENCES gmail_cv_imports(id,recruitment_session_id),
          ADD FOREIGN KEY(actor_id) REFERENCES users;
        ALTER TABLE candidate_emails ADD FOREIGN KEY(import_id,cv_id,session_id) REFERENCES gmail_cv_imports(id,cv_id,recruitment_session_id);
        ALTER TABLE offers ADD FOREIGN KEY(cv_id,recruitment_session_id) REFERENCES cvs(id,recruitment_session_id);
        ALTER TABLE jd_approval_events ADD FOREIGN KEY(jd_id) REFERENCES job_descriptions, ADD FOREIGN KEY(actor_id) REFERENCES users;
        """)
        module = importlib.util.spec_from_file_location(
            'pi', ROOT / 'migrations/versions/p01_process_event_foundation.py'
        )
        revision = importlib.util.module_from_spec(module)
        module.loader.exec_module(revision)
        with Operations.context(MigrationContext.configure(conn)):
            revision.upgrade()

        def change(statement, values, when):
            # On this synthetic DB only, timestamp simulated writes on the scenario clock.
            first = sql('SELECT coalesce(max(id),0) FROM pi.event').scalar()
            sql(statement, values)
            sql(
                'UPDATE pi.event SET occurred_at=%s, recorded_at=%s WHERE id>%s',
                (when, when, first),
            )

        for role, count in [('HM', 1), ('HR_MANAGER', 1), ('HR', 8)]:
            for i in range(count):
                sql(
                    'INSERT INTO users VALUES (%s,%s,%s)',
                    (uid(role + str(i)), f'{role} Demo {i + 1}', role),
                )
        jobs = [
            'Backend Java',
            'Frontend React',
            'QA',
            'Data Engineer',
            'DevOps',
            'Business Analyst',
        ]
        for j, title in enumerate(jobs):
            jd = uid(f'jd{j}')
            sql(
                'INSERT INTO job_descriptions VALUES (%s,%s,%s)',
                (jd, title, uid('HM0')),
            )
            for day, action in enumerate(['SUBMITTED', 'COMPLETED', 'APPROVED']):
                when = AS_OF - timedelta(days=330 - day)
                change(
                    'INSERT INTO jd_approval_events VALUES (%s,%s,%s,%s,%s)',
                    (
                        uid(f'jd{j}/{action}'),
                        when,
                        jd,
                        action,
                        uid('HM0' if day == 0 else 'HR_MANAGER0'),
                    ),
                    when,
                )
        for n in range(48):
            sid, hr = uid(f'session{n}'), uid(f'HR{n % 8}')
            closed = n < 36
            start = AS_OF - timedelta(days=290 - 5 * n if closed else 38 - n % 5)
            scenario = (
                'historical'
                if closed
                else ['recent_influx', 'screening_backlog', 'interview_queue'][n % 3]
            )
            change(
                'INSERT INTO recruitment_sessions VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                (
                    sid,
                    uid(f'jd{n % 6}'),
                    start,
                    'OPEN',
                    hr,
                    4 + n % 3,
                    start + timedelta(days=45),
                    start + timedelta(days=35),
                    scenario,
                ),
                start,
            )
            for i in range(28 + rng.randrange(18)):
                key = f'{n}/{i}'
                cv, person, imp = uid('cv' + key), uid('person' + key), 'demo-' + key
                arrival = start + timedelta(hours=rng.randrange(1, 360))
                target = rng.choice(
                    [
                        'rejected',
                        'rejected',
                        'offer_failed',
                        'hired',
                        'interview_failed',
                        'screen_failed',
                    ]
                )
                if not closed and i % 2 == 0:
                    target = {
                        'recent_influx': 'pending',
                        'screening_backlog': 'pending_screen',
                        'interview_queue': 'pending_schedule',
                    }[scenario]
                    if target == 'pending':
                        arrival = AS_OF - timedelta(hours=rng.randrange(1, 22))
                sql(
                    'INSERT INTO candidates VALUES (%s,%s,%s)',
                    (
                        person,
                        f'Demo {n + 1}-{i + 1}',
                        f'applicant-{n}-{i}@example.invalid',
                    ),
                )
                change(
                    'INSERT INTO cvs VALUES (%s,%s,NULL,%s,%s)',
                    (cv, sid, 'ACTIVE', person),
                    arrival,
                )
                change(
                    'INSERT INTO gmail_cv_imports VALUES (%s,%s,%s,%s,%s)',
                    (imp, arrival, sid, cv, 'EMAIL_ALIAS'),
                    arrival,
                )
                if target == 'pending':
                    continue
                when = arrival + timedelta(hours=5)

                def intake(action):
                    change(
                        'INSERT INTO gmail_intake_events VALUES (%s,%s,%s,%s,%s,%s)',
                        (uid(key + action), when, sid, imp, action, hr),
                        when,
                    )

                def status(value):
                    change('UPDATE cvs SET status=%s WHERE id=%s', (value, cv), when)

                intake('reject' if target == 'rejected' else 'accept')
                if target in ('rejected', 'pending_screen'):
                    continue
                when += timedelta(days=2)
                intake(
                    'screening_rejected'
                    if target == 'screen_failed'
                    else 'screening_passed'
                )
                status('CV_FAILED' if target == 'screen_failed' else 'CV_PASSED')
                if target in ('screen_failed', 'pending_schedule'):
                    continue
                when += timedelta(days=1)
                change(
                    'UPDATE cvs SET interview_schedule=%s WHERE id=%s',
                    ((when + timedelta(days=2)).isoformat(), cv),
                    when,
                )
                change(
                    'INSERT INTO candidate_emails VALUES (%s,%s,%s,%s,%s,%s,%s)',
                    (
                        uid('mail' + key),
                        when + timedelta(minutes=15),
                        sid,
                        cv,
                        'SENT',
                        'INTERVIEW',
                        imp,
                    ),
                    when + timedelta(minutes=15),
                )
                when += timedelta(days=2)
                status(
                    'INTERVIEW_FAILED'
                    if target == 'interview_failed'
                    else 'INTERVIEW_PASSED'
                )
                if target == 'interview_failed':
                    continue
                when += timedelta(minutes=30)
                offer = uid('offer' + key)
                change(
                    'INSERT INTO offers VALUES (%s,%s,%s,%s,%s)',
                    (offer, sid, cv, when, 'PENDING_OFFER'),
                    when,
                )
                for value in (
                    'OFFER_SET',
                    'OFFER_SENT',
                    'ACCEPTED' if target == 'hired' else 'REJECTED',
                ):
                    when += timedelta(hours=12)
                    change(
                        'UPDATE offers SET status=%s WHERE id=%s', (value, offer), when
                    )
                if target == 'hired':
                    status('HIRED')
            if closed:
                change(
                    "UPDATE recruitment_sessions SET status='CLOSED' WHERE id=%s",
                    (sid,),
                    start + timedelta(days=45),
                )
        assert sql('SELECT count(*) FROM pi.data_quality').scalar() == 0
        assert (
            sql("SELECT count(*) FROM offers WHERE status='ACCEPTED'").scalar()
            == sql("SELECT count(*) FROM cvs WHERE status='HIRED'").scalar()
            == sql('SELECT count(*) FROM pi.accepted_hires').scalar()
        )
        assert sql('SELECT max(occurred_at) FROM pi.event').scalar() <= AS_OF
        sql(
            'ALTER TABLE job_descriptions ADD COLUMN role text GENERATED ALWAYS AS (title) STORED'
        )
        sql('ALTER TABLE cvs ADD COLUMN deleted_at timestamptz')
        sql(
            'ALTER TABLE users ADD COLUMN is_active bool DEFAULT true, ADD COLUMN deleted_at timestamptz'
        )
        if investigation:
            path = ROOT / 'migrations/versions/p03_pi_investigation.py'
            spec = importlib.util.spec_from_file_location('investigation', path)
            phase3 = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(phase3)
            with Operations.context(MigrationContext.configure(conn)):
                phase3.upgrade()
        sql('INSERT INTO demo_manifest VALUES (1,%s)', (AS_OF,))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument(
        '--investigation', action='store_true', help='Build a separate Phase 3 DB'
    )
    build(investigation=parser.parse_args().investigation)
