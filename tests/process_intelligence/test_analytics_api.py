import os
from types import SimpleNamespace

import pytest
from dishka import Provider, Scope, make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.testclient import TestClient
from sqlactive import DBConnection
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from core.app import create_app
from modules.auth.presentation.dependencies import get_current_user
from modules.process_intelligence.api import router
from modules.users.domain.enums import Role


@pytest.fixture
def client():
    engine = create_async_engine(
        'postgresql+asyncpg://pi_test@127.0.0.1:55439/pi_recruitment_demo',
        poolclass=NullPool,
    )
    db = SimpleNamespace(async_sessionmaker=async_sessionmaker(engine))
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: db, provides=DBConnection)
    app = create_app(
        container=make_async_container(provider, FastapiProvider()), routers=[router]
    )
    with TestClient(app) as test:
        yield test


@pytest.mark.parametrize(
    'role', [Role.HR, Role.ADMIN, Role.HIRING_MANAGER, Role.TECHNICAL_INTERVIEWER]
)
def test_denied(client, role):
    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        role=role
    )
    assert client.get('/api/v1/process-intelligence/portfolio').status_code == 403
    assert client.get('/api/v1/process-intelligence/sessions').status_code == 403
    assert (
        client.get(
            '/api/v1/process-intelligence/sessions/00000000-0000-0000-0000-000000000001'
        ).status_code
        == 403
    )


@pytest.mark.skipif(
    os.getenv('PI_SYNTHETIC_TEST') != '1', reason='local synthetic demo required'
)
def test_portfolio_drills_into_same_session(client):
    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        role=Role.HR_MANAGER
    )
    root = '/api/v1/process-intelligence/'
    portfolio = client.get(root + 'portfolio').json()['data']
    assert len(portfolio['sessions']) == 48
    assert len(client.get(root + 'sessions').json()['data']['sessions']) == 48
    session = portfolio['sessions'][0]
    detail = client.get(root + 'sessions/' + session['id']).json()['data']['sessions'][
        0
    ]
    assert detail['waiting'] == session['waiting'] > 0
    assert detail['get_coverage'] == session['get_coverage']
    assert all(e['session_id'] == session['id'] for e in detail['events'])
    assert (
        len(
            client.get(root + 'portfolio', params={'session_id': session['id']}).json()[
                'data'
            ]['sessions']
        )
        == 1
    )
