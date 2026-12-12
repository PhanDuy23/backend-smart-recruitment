"""Exercise the investigation API and persistence on the isolated demo database."""

import os
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from dishka import Provider, Scope, make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.testclient import TestClient
from sqlactive import DBConnection
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from core.app import create_app
from core.config import settings
from modules.auth.presentation.dependencies import get_current_user
from modules.process_intelligence.investigation_api import router
from modules.users.domain.enums import Role

PATH = '/api/v1/process-intelligence/investigations'
URL = 'postgresql+asyncpg://pi_test@127.0.0.1:55439/pi_investigation_demo'


@pytest.mark.skipif(
    os.getenv('PI_SYNTHETIC_TEST') != '1', reason='local PostgreSQL only'
)
def test_investigation_migration_rollback():
    engine = create_engine(
        URL.replace('+asyncpg', '+psycopg2').replace(
            'pi_investigation_demo', 'pi_synthetic'
        )
    )
    revision = run_path(
        str(
            Path(__file__).resolve().parents[2]
            / 'migrations/versions/p03_pi_investigation.py'
        )
    )
    try:
        with (
            engine.connect() as conn,
            Operations.context(MigrationContext.configure(conn)),
        ):
            conn.exec_driver_sql('CREATE SCHEMA pi')
            revision['upgrade']()
            assert conn.exec_driver_sql(
                "SELECT to_regclass('pi.investigation')"
            ).scalar()
            revision['downgrade']()
            assert (
                conn.exec_driver_sql("SELECT to_regclass('pi.investigation')").scalar()
                is None
            )
            revision['upgrade']()
            assert conn.exec_driver_sql(
                "SELECT to_regclass('pi.investigation')"
            ).scalar()
    finally:
        engine.dispose()


@pytest.fixture
def client():
    db = SimpleNamespace(
        async_sessionmaker=async_sessionmaker(
            create_async_engine(URL, poolclass=NullPool)
        )
    )
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: db, provides=DBConnection)
    app = create_app(
        container=make_async_container(provider, FastapiProvider()),
        routers=[router],
    )
    with TestClient(app) as test:
        yield test


@pytest.mark.parametrize(
    'role', [Role.ADMIN, Role.HR, Role.HIRING_MANAGER, Role.TECHNICAL_INTERVIEWER]
)
def test_denied(client, role):
    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=uuid4(), role=role
    )
    assert client.get(PATH).status_code == 403
    assert client.get(f'{PATH}/{uuid4()}').status_code == 403
    assert client.post(f'{PATH}/{uuid4()}/cancel').status_code == 403
    payload = {
        'run_id': str(uuid4()),
        'session_ids': [str(uuid4())],
        'objective': 'coverage',
        'stage': 'review',
    }
    assert client.post(PATH, json=payload).status_code == 403


@pytest.mark.skipif(
    os.getenv('PI_SYNTHETIC_TEST') != '1', reason='requires the isolated demo'
)
def test_peer_scope_and_expired_result(client, monkeypatch):
    engine = create_engine(URL.replace('+asyncpg', '+psycopg2'))
    with engine.connect() as conn:
        owner = conn.exec_driver_sql(
            "SELECT id FROM users WHERE role='HR_MANAGER'"
        ).scalar_one()
        pairs = conn.exec_driver_sql(
            'SELECT DISTINCT ON(jd_id) jd_id,id FROM recruitment_sessions'
        ).all()
    engine.dispose()
    monkeypatch.setattr(
        settings.investigation,
        'api_key',
        type(settings.investigation.api_key)('fixture'),
    )
    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=owner, role=Role.HR_MANAGER
    )
    run_id = str(uuid4())
    focus, other = str(pairs[0].id), str(pairs[1].id)
    payload = {
        'run_id': run_id,
        'session_ids': [focus, other],
        'focus_session_id': focus,
        'objective': 'benchmark',
        'stage': 'review',
    }
    assert client.post(PATH, json=payload).status_code == 422
    engine = create_engine(URL.replace('+asyncpg', '+psycopg2'))
    with engine.begin() as db:
        db.exec_driver_sql(
            """
            INSERT INTO pi.investigation (id,owner_id,request,status,expires_at,result)
            VALUES (%s,%s,'{}','running',now()-interval '1 second',jsonb_build_object('as_of',now()))
        """,
            (run_id, owner),
        )
    engine.dispose()
    data = client.get(f'{PATH}/{run_id}').json()['data']
    assert data['status'] == 'partial'
    assert data['result']['interrupted'] is True
    # The account is absent by the time the worker verifies the database role.
    missing_owner = uuid4()
    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=missing_owner, role=Role.HR_MANAGER
    )
    revoked_id = str(uuid4())
    assert (
        client.post(
            PATH, json={**payload, 'run_id': revoked_id, 'session_ids': [focus]}
        ).status_code
        == 202
    )
    revoked = client.get(f'{PATH}/{revoked_id}').json()['data']
    assert revoked['status'] == 'cancelled'
    assert revoked['result']['access_revoked'] is True


@pytest.mark.skipif(
    os.getenv('PI_SYNTHETIC_TEST') != '1',
    reason='requires the isolated investigation demo',
)
def test_stored_run_is_private_and_idempotent(client, monkeypatch):
    engine = create_engine(URL.replace('+asyncpg', '+psycopg2'))
    with engine.connect() as conn:
        owner = conn.exec_driver_sql(
            "SELECT id FROM users WHERE role='HR_MANAGER'"
        ).scalar_one()
        session_id = conn.exec_driver_sql(
            'SELECT id FROM recruitment_sessions ORDER BY id LIMIT 1'
        ).scalar_one()
    engine.dispose()
    monkeypatch.setattr(
        settings.investigation,
        'api_key',
        type(settings.investigation.api_key)('fixture'),
    )
    turns = []

    async def generate(_self: object, contents: list[dict]) -> dict:
        turns.append(contents)
        if len(turns) == 1:
            call = {'name': 'get_coverage', 'args': {'session': 'S1'}}
        else:
            coverage = contents[-1]['parts'][0]['functionResponse']['response'][
                'metrics'
            ]
            status = (
                'supported'
                if coverage['ordered'] < coverage['total']
                else 'contradicted'
            )
            call = {
                'name': 'submit_conclusion',
                'args': {
                    'hypotheses': [
                        {
                            'hypothesis': 'missing_history',
                            'status': status,
                            'evidence_ref': 'E1',
                            'counter_refs': [],
                        },
                    ],
                    'actions': [],
                },
            }
        return {
            'candidates': [
                {'content': {'role': 'model', 'parts': [{'functionCall': call}]}}
            ]
        }

    monkeypatch.setattr(
        'modules.process_intelligence.investigation_agent.GeminiInvestigator.generate',
        generate,
    )
    actor = SimpleNamespace(id=owner, role=Role.HR_MANAGER)
    client.app.dependency_overrides[get_current_user] = lambda: actor
    payload = {
        'run_id': str(uuid4()),
        'session_ids': [str(session_id)],
        'objective': 'coverage',
        'stage': 'review',
    }
    assert (
        client.post(
            PATH, json={**payload, 'session_ids': [str(UUID(int=42))]}
        ).status_code
        == 404
    )
    assert client.post(PATH, json=payload).status_code == 202
    assert client.post(PATH, json=payload).status_code == 202
    stored = client.get(f'{PATH}/{payload["run_id"]}').json()['data']
    assert stored['status'] == 'completed'
    evidence = stored['result']['evidence']['E1']
    assert evidence['sources'][0]['session_id'] == str(session_id)
    assert evidence['as_of'] == stored['result']['as_of']
    assert stored['result']['watermark'] >= max(
        event['event_id'] for event in evidence['sources'][0]['events']
    )
    assert len(turns) == 2
    actor.id = uuid4()
    assert client.get(f'{PATH}/{payload["run_id"]}').status_code == 404
    assert client.post(f'{PATH}/{payload["run_id"]}/cancel').status_code == 404
    assert client.get(PATH).json()['data'] == []
