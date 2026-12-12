"""Opt-in PostgreSQL fixture for the complete read/investigate/approve journey."""

import os
import runpy
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine

from core.config import settings
from modules.auth.presentation.dependencies import get_current_user
from modules.process_intelligence.investigation_api import router as investigations
from modules.users.domain.enums import Role
from tests.process_intelligence.test_operations import (
    DATABASE,
    PATH,
    actor_override,
    operations_client,
    seed,
    uid,
)


def seed_events(db):
    # Expand the deliberately minimal Phase 1 fixture to the actual journal input types.
    for table, col in [
        ('cvs', 'id'),
        ('gmail_cv_imports', 'cv_id'),
        ('offers', 'cv_id'),
    ]:
        db.exec_driver_sql(
            f"ALTER TABLE {table} ALTER COLUMN {col} TYPE uuid USING lpad(to_hex({col}),32,'0')::uuid"
        )
    db.exec_driver_sql("""
        ALTER TABLE gmail_cv_imports ADD id text DEFAULT gen_random_uuid()::text,
          ADD imported_at timestamptz DEFAULT now(), ADD routing_reason text DEFAULT 'EMAIL_ALIAS';
        ALTER TABLE offers ADD id uuid DEFAULT gen_random_uuid(), ADD created_at timestamptz DEFAULT now();
        CREATE TABLE gmail_intake_events(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),created_at timestamptz,session_id uuid,import_id text,action text,actor_id uuid);
        CREATE TABLE jd_approval_events(id uuid PRIMARY KEY,created_at timestamptz,jd_id uuid,action text,actor_id uuid);
        CREATE TABLE candidate_emails(id uuid PRIMARY KEY,sent_at timestamptz,session_id uuid,cv_id uuid,status text,kind text,import_id text);
    """)
    versions = Path(__file__).resolve().parents[2] / 'migrations/versions'
    with Operations.context(MigrationContext.configure(db)):
        for name in ('p01_process_event_foundation', 'p03_pi_investigation'):
            runpy.run_path(str(versions / (name + '.py')))['upgrade']()
    db.exec_driver_sql(
        'UPDATE recruitment_sessions SET assigned_hr_id=NULL WHERE id=%s', (uid(10),)
    )
    db.exec_driver_sql(
        "UPDATE job_descriptions SET role='Kỹ sư tích hợp' WHERE id=%s", (uid(14),)
    )
    db.exec_driver_sql(
        "INSERT INTO candidate_emails(id,session_id,status) VALUES(gen_random_uuid(),%s,'QUEUED')",
        (uid(14),),
    )
    # Same transition frequency, different age. Everything here is synthetic.
    for sid, age in [(14, 72), (12, 2)]:
        for n in range(8):
            cv = uuid4()
            db.exec_driver_sql(
                "INSERT INTO cvs VALUES (%s,1,%s,'ACTIVE',NULL,NULL)", (cv, uid(sid))
            )
            imp = db.exec_driver_sql(
                """INSERT INTO gmail_cv_imports(cv_id,recruitment_session_id,intake_status,screening_result,imported_at)
                VALUES (%s,%s,%s,'PENDING',now()-%s*interval '1 hour') RETURNING id""",
                (
                    cv,
                    uid(sid),
                    'ACCEPTED' if n < 5 else 'PENDING_REVIEW',
                    100 if n < 5 else age,
                ),
            ).scalar_one()
            if n < 5:
                db.exec_driver_sql(
                    """INSERT INTO gmail_intake_events(created_at,session_id,import_id,action)
                        VALUES(now()-interval '96 hour',%s,%s,'accept')""",
                    (uid(sid), imp),
                )


@contextmanager
def demo_client():
    name = 'ops_review_' + uuid4().hex
    prefix = DATABASE.rsplit('/', 1)[0] + '/'
    admin = create_engine(
        'postgresql+psycopg2://' + DATABASE, isolation_level='AUTOCOMMIT'
    )
    with admin.connect() as db:
        db.exec_driver_sql('CREATE DATABASE ' + name + ' TEMPLATE template0')
    demo = create_engine('postgresql+psycopg2://' + prefix + name)
    try:
        with demo.begin() as db:
            seed(db)
            seed_events(db)
        with operations_client(prefix + name, 'public', [investigations]) as client:
            yield client
    finally:
        demo.dispose()
        with admin.connect() as db:
            db.exec_driver_sql('DROP DATABASE ' + name)
        admin.dispose()


@pytest.mark.skipif(
    os.getenv('PI_SYNTHETIC_TEST') != '1', reason='isolated local PostgreSQL only'
)
def test_detection_and_confirm():
    with demo_client() as client:
        signals = client.get(PATH + '/signals').json()['data']['sessions']

        def stage(sid: int) -> dict:
            row = next(r for r in signals if r['id'] == str(uid(sid)))
            return next(v for v in row['stage_signals'] if v['stage'] == 'review')

        assert stage(14)['bottleneck'] is True
        assert stage(14)['old_cases'] == 3
        assert stage(14)['completed']['p90'] == 4
        assert stage(12)['bottleneck'] is False
        assert stage(12)['old_cases'] == 0

        with patch.object(
            settings.investigation, 'api_key', type(settings.investigation.api_key)('')
        ):
            denied = client.post(
                '/api/v1/process-intelligence/investigations',
                json={
                    'run_id': str(uuid4()),
                    'objective': 'coordination',
                    'focus_session_id': str(uid(14)),
                    'stage': 'review',
                    'session_ids': [str(uid(14))],
                },
            )
            assert denied.status_code == 503
            assert client.get(PATH).status_code == 200
        # An open session without a trace must stop before calling Gemini.
        empty_id = str(uuid4())
        with (
            patch.object(
                settings.investigation,
                'api_key',
                type(settings.investigation.api_key)('synthetic-only'),
            ),
            patch(
                'modules.process_intelligence.investigation_agent.GeminiInvestigator.generate',
                side_effect=AssertionError('No model call for an empty trace'),
            ) as generate,
        ):
            api = '/api/v1/process-intelligence/investigations'
            assert (
                client.post(
                    api,
                    json={
                        'run_id': empty_id,
                        'objective': 'coordination',
                        'stage': 'review',
                        'focus_session_id': str(uid(11)),
                        'session_ids': [str(uid(11))],
                    },
                ).status_code
                == 202
            )
            run = client.get(api + '/' + empty_id).json()['data']
            assert run['status'] == 'insufficient_data'
            assert run['result']['model_calls'] == 0
            generate.assert_not_called()
        url = PATH + '/' + str(uid(14)) + '/handoff'
        plan = client.get(url).json()['data']
        assert plan['pending_mail'] == {'QUEUED': 1}
        c = plan['choices'][0]
        assert c['suggested'] is True
        assert c['id'] == str(uid(2))
        assert c['after']['queues']['intake'] == 3
        assert c['after']['queues']['screen'] == 5
        assert (
            plan['after_source']['queues']['intake']
            == plan['source']['queues']['intake'] - 3
        )
        body = {'reviewed': True, 'hr_id': c['id'], 'version': c['version']}
        assert client.post(url, json={**body, 'reviewed': False}).status_code == 422
        assert client.post(url, json={**body, 'version': 'a' * 64}).status_code == 409
        # Opening another session changes the receiver's workload since preview.
        assert (
            client.post(
                '/api/v1/recruitment-sessions',
                json={'jd_id': str(uid(16)), 'assigned_hr_id': str(uid(2))},
            ).status_code
            == 201
        )
        assert client.post(url, json=body).status_code == 409
        body['version'] = client.get(url).json()['data']['choices'][0]['version']
        assert client.post(url, json=body).status_code == 200
        assert client.post(url, json=body).status_code == 409
        steady = client.get(PATH + '/' + str(uid(12)) + '/handoff').json()['data']
        assert not any(option['suggested'] for option in steady['choices'])
        assert client.get(PATH + '/' + str(uid(15)) + '/handoff').status_code == 409

        for role in (
            Role.HR,
            Role.ADMIN,
            Role.HIRING_MANAGER,
            Role.TECHNICAL_INTERVIEWER,
        ):
            client.app.dependency_overrides[get_current_user] = actor_override(role)
            assert client.get(url).status_code == 403
            assert client.post(url, json=body).status_code == 403
            assert client.get(PATH + '/signals').status_code == 403


def test_workload_claim_requires_matching_tool_direction_and_known_data():
    from modules.process_intelligence.investigation_tools import (
        Conclusion,
        ToolArgs,
        ToolRegistry,
        validate_conclusion,
    )
    from tests.process_intelligence.test_investigation import snapshot

    for available, count, unknown, status in [
        (True, 1, 0, 'supported'),
        (True, 0, 0, 'contradicted'),
        (True, 1, 1, 'inconclusive'),
        (False, 0, 0, 'inconclusive'),
    ]:
        data = snapshot(influx=False)
        data['sessions'][0]['workload'] = {
            'available': available,
            'suggested_alternatives': count,
            'unclassified': unknown,
        }
        registry = ToolRegistry(data)
        ref = registry.run('inspect_hr_workload', ToolArgs(session='S1'))[
            'evidence_ref'
        ]
        other = registry.run('get_coverage', ToolArgs(session='S1'))['evidence_ref']

        def conclude(reference: str, direction: str, registry=registry) -> tuple:
            args = Conclusion(
                hypotheses=[
                    {
                        'hypothesis': 'handoff_option',
                        'status': direction,
                        'evidence_ref': reference,
                        'counter_refs': [],
                    }
                ],
                actions=['review_handoff'],
            )
            return validate_conclusion(args, registry)

        valid, actions, dropped = conclude(ref, status)
        assert valid
        assert not dropped
        assert bool(actions) == (status == 'supported')
        assert conclude(other, status)[2] == 1
        assert conclude('E99', status)[2] == 1
        assert (
            conclude(ref, 'contradicted' if status == 'supported' else 'supported')[2]
            == 1
        )


@pytest.mark.skipif(
    os.getenv('PI_SYNTHETIC_TEST') != '1', reason='isolated local PostgreSQL only'
)
def test_two_managers_confirm_the_same_snapshot():
    with demo_client() as client:
        url = PATH + '/' + str(uid(14)) + '/handoff'
        choice = client.get(url).json()['data']['choices'][0]
        body = {'hr_id': choice['id'], 'version': choice['version'], 'reviewed': True}
        barrier = Barrier(2)

        def submit(_: int) -> int:
            barrier.wait(timeout=5)
            return client.post(url, json=body).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(submit, range(2))) == [200, 409]
        assert (
            client.get(url).json()['data']['session']['assigned_hr_id'] == choice['id']
        )
