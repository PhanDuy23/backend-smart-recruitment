from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Self
from uuid import uuid4

from dishka import Provider, Scope, make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.testclient import TestClient
from sqlactive import DBConnection

from core.app import create_app
from modules.auth.presentation.dependencies import get_current_user
from modules.dashboard.api import period_start, router
from modules.users.domain.enums import Role


def test_period_start_uses_vietnam_calendar():
    # UTC Sunday evening is already Monday and a new month in Vietnam.
    now = datetime(2026, 11, 30, 18, tzinfo=UTC)
    assert period_start('month', now) == datetime(2026, 11, 30, 17, tzinfo=UTC)
    assert period_start('week', now) == datetime(2026, 11, 29, 17, tzinfo=UTC)


def test_analytics_scope_and_aggregate_contract():
    class FakeDb:
        def __init__(self) -> None:
            self.statements = []

        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(self, *_args) -> bool:
            return False

        async def execute(self, statement) -> SimpleNamespace:
            self.statements.append(str(statement))
            return SimpleNamespace(all=list)

    db = FakeDb()
    conn = SimpleNamespace(async_sessionmaker=lambda: db)
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: conn, provides=DBConnection)
    app = create_app(
        container=make_async_container(provider, FastapiProvider()), routers=[router]
    )
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=uuid4(), role=Role.HR
    )
    with TestClient(app) as client:
        assert client.get('/api/v1/dashboard/hr-manager/analytics').status_code == 403
        assert db.statements == []
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
            id=uuid4(), role=Role.HR_MANAGER
        )
        result = client.get('/api/v1/dashboard/hr-manager/analytics?period=month')
        assert result.status_code == 200
        assert result.json()['data']['activity'] == []
        assert result.json()['data']['timezone'] == 'Asia/Ho_Chi_Minh'
        assert len(db.statements) == 3
        assert all('deleted_at IS NULL' in statement for statement in db.statements)
        assert (
            client.get(
                '/api/v1/dashboard/hr-manager/analytics?period=invalid'
            ).status_code
            == 422
        )
