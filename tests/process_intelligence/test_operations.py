"""Phase 1 uses an isolated, disposable namespace on the local synthetic PostgreSQL."""

import os
from collections.abc import Callable
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from dishka import Provider, Scope, make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.testclient import TestClient
from sqlactive import DBConnection
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from sqlalchemy.schema import CreateSchema, DropSchema

from core.app import create_app
from modules.auth.presentation.dependencies import get_current_user
from modules.notifications.models import NotificationModel
from modules.process_intelligence.api import router
from modules.process_intelligence.operations import deadline_status
from modules.recruitment_sessions.models import (
    JobDescriptionModel,
    RecruitmentSessionModel,
)
from modules.recruitment_sessions.sessions_api import router as sessions_router
from modules.recruitment_sessions.sessions_service import RecruitmentSessionService
from modules.users.domain.enums import Role
from modules.users.infrastructure.persistence.models.orm import UserModel

PATH = '/api/v1/process-intelligence/operations'
DATABASE = 'pi_test@127.0.0.1:55439/pi_synthetic'


def uid(i):
    return UUID(int=i)


def actor_override(role: Role) -> Callable:
    return lambda: SimpleNamespace(role=role)


@pytest.mark.parametrize(
    ('seconds', 'expected'),
    [
        (-1, 'overdue'),
        (0, 'urgent'),
        (172800, 'urgent'),
        (172801, 'near'),
        (432000, 'near'),
        (432001, None),
    ],
)
def test_exact_deadlines(seconds, expected):
    now = datetime.now(UTC)
    due = now + timedelta(seconds=seconds)
    assert deadline_status(due, now, 1) == expected
    assert deadline_status(due, now, 0) is None
    assert deadline_status(None, now, 1) is None


def seed_portfolio(db):
    UserModel.metadata.create_all(
        db,
        tables=[
            UserModel.__table__,
            JobDescriptionModel.__table__,
            RecruitmentSessionModel.__table__,
            NotificationModel.__table__,
        ],
    )
    for i, name, role in [
        (1, 'Mai Anh', 'HR'),
        (2, 'Thu Hà', 'HR'),
        (3, 'Khóa', 'HR'),
        (4, 'Quản lý', 'HR_MANAGER'),
        (5, 'Chuyên môn', 'HIRING_MANAGER'),
        (6, 'Đã xóa', 'HR'),
    ]:
        db.execute(
            UserModel.__table__.insert().values(
                id=uid(i),
                username=f'user{i}',
                fullname=name,
                email=f'u{i}@example.test',
                password=uuid4().hex,
                gender='FEMALE',
                role=role,
                is_active=i != 3,
                deleted_at=datetime.now(UTC) if i == 6 else None,
            )
        )
    now = datetime.now(UTC)
    for i, title, owner, days, target in [
        (10, 'Backend Developer', 1, -1, 3),
        (11, 'Frontend Developer', 3, 10, 1),
        (12, 'Data Analyst', 1, 4, 2),
        (13, 'Đã đủ người', 1, 1, 1),
        (14, 'Chỉ hết hạn nhận CV', 1, None, 1),
        (15, 'Phiên đã đóng', 1, -10, 3),
        (16, 'Mobile Developer', None, None, 1),
    ]:
        db.execute(
            JobDescriptionModel.__table__.insert().values(
                id=uid(i),
                role=title,
                level='Middle',
                skills=[],
                description='Test',
                required_experience='Test',
                status='APPROVED',
                created_by=uid(5),
            )
        )
        if i != 16:
            db.execute(
                RecruitmentSessionModel.__table__.insert().values(
                    id=uid(i),
                    jd_id=uid(i),
                    intake_code=f'cv-{i}',
                    hiring_manager_id=uid(5),
                    assigned_hr_id=uid(owner),
                    sla_due_at=None if days is None else now + timedelta(days=days),
                    application_deadline=now - timedelta(days=3),
                    headcount=target,
                    status='CLOSED' if i == 15 else 'OPEN',
                )
            )


def seed(db):
    seed_portfolio(db)
    # Only the business columns used by the projection; deliberately no PI tables.
    db.exec_driver_sql("""
      CREATE TABLE candidates(id int PRIMARY KEY, deleted_at timestamptz);
      CREATE TABLE cvs(id int PRIMARY KEY, candidate_id int, recruitment_session_id uuid,
                       status text, interview_schedule text, deleted_at timestamptz);
      CREATE TABLE gmail_cv_imports(cv_id int,recruitment_session_id uuid,intake_status text,screening_result text);
      CREATE TABLE offers(cv_id int,recruitment_session_id uuid,status text,candidate_id int DEFAULT 1);
      CREATE TABLE candidate_emails(session_id uuid, status text);
      INSERT INTO candidates VALUES (1,NULL),(2,now());
    """)
    for i, status in enumerate(
        [
            'ACTIVE',
            'ACTIVE',
            'CV_PASSED',
            'CV_PASSED',
            'INTERVIEW_PASSED',
            'ACTIVE',
            'HIRED',
            'DRAFT',
            'CV_FAILED',
            'ACTIVE',
            'ACTIVE',
            'ACTIVE',
        ],
        1,
    ):
        db.execute(
            text('INSERT INTO cvs VALUES (:i,:p,:sid,:status,:schedule,:deleted)'),
            {
                'i': i,
                'p': 2 if i == 11 else 1,
                'sid': uid(10),
                'status': status,
                'schedule': 'confirmed' if i == 4 else None,
                'deleted': datetime.now(UTC) if i == 12 else None,
            },
        )
    for i, intake in [
        (1, 'PENDING_REVIEW'),
        (1, 'PENDING_REVIEW'),
        (2, 'ACCEPTED'),
        (10, 'ACCEPTED'),
        (10, 'INVALID'),
        (11, 'PENDING_REVIEW'),
        (12, 'PENDING_REVIEW'),
        (99, 'PENDING_REVIEW'),
    ]:
        db.execute(
            text("INSERT INTO gmail_cv_imports VALUES (:i,:sid,:state,'PENDING')"),
            {'i': i, 'sid': uid(10), 'state': intake},
        )
    db.execute(
        text("INSERT INTO cvs VALUES (20,1,:sid,'HIRED',NULL,NULL)"), {'sid': uid(13)}
    )
    for i, sid, status in [
        (6, 10, 'OFFER_SENT'),
        (6, 10, 'OFFER_SENT'),
        (7, 10, 'ACCEPTED'),
        (7, 10, 'ACCEPTED'),
        (20, 13, 'ACCEPTED'),
        (20, 10, 'ACCEPTED'),
    ]:
        db.execute(
            text('INSERT INTO offers VALUES (:i,:sid,:state)'),
            {'i': i, 'sid': uid(sid), 'state': status},
        )


@contextmanager
def isolated_client(extra_seed=None, *, seed_data=seed, extra_routers=()):
    schema = 'ops_test_' + uuid4().hex
    admin = create_engine('postgresql+psycopg2://' + DATABASE)
    with admin.begin() as db:
        db.execute(CreateSchema(schema))
    try:
        with admin.begin() as db:
            db.exec_driver_sql(f'SET LOCAL search_path TO {schema}')
            seed_data(db)
            if extra_seed is not None:
                extra_seed(db)
        with operations_client(DATABASE, schema, extra_routers) as client:
            yield client
    finally:
        with admin.begin() as db:
            db.execute(DropSchema(schema, cascade=True))
        admin.dispose()


@pytest.mark.skipif(
    os.getenv('PI_SYNTHETIC_TEST') != '1', reason='local synthetic PostgreSQL required'
)
def test_snapshot_and_handoff():
    with isolated_client() as client:
        result = client.get(PATH)
        assert result.status_code == 200, result.text
        data = result.json()['data']
        assert data['allocation']['status'] == 'insufficient_data'
        assert data['allocation']['recommendations'] == []
        assert data['allocation']['spread_before'] is None
        assert data['new_session_candidates'] == [str(uid(2))]
        assert client.get(PATH + '/signals').status_code == 404
        alerts = data['alerts']
        assert [a['title'] for a in alerts] == [
            'Backend Developer',
            'Frontend Developer',
            'Data Analyst',
        ]
        first = alerts[0]
        assert first['accepted'] == 1
        assert first['missing'] == 2
        assert first['deadline'] == 'overdue'
        assert first['queues'] == {
            'intake': 1,
            'screen': 1,
            'schedule': 1,
            'interview': 1,
            'offer': 1,
            'reply': 1,
        }
        assert first['unknown'] == 2
        assert first['unmatched'] == 1
        assert alerts[1]['needs_hr']
        assert alerts[1]['deadline'] is None
        assert alerts[2]['deadline'] == 'near'
        staff = data['staff']
        assert [h['fullname'] for h in staff] == ['Mai Anh', 'Thu Hà']
        assert (
            staff[0]['sessions'],
            staff[0]['near'],
            staff[0]['overdue'],
            staff[0]['missing'],
        ) == (4, 1, 1, 5)
        assert staff[0]['queues'] == first['queues']
        assert staff[1]['sessions'] == 0
        chosen = staff[1]['id']
        assert sum(staff[1]['queues'].values()) == 0
        assert staff[1]['unknown'] == 0
        created = client.post(
            '/api/v1/recruitment-sessions',
            json={'jd_id': str(uid(16)), 'assigned_hr_id': chosen},
        )
        assert created.status_code == 201, created.text
        assert created.json()['data']['assigned_hr_id'] == chosen
        assert client.get(PATH).json()['data']['staff'][1]['sessions'] == 1
        for role in Role:
            if role != Role.HR_MANAGER:
                client.app.dependency_overrides[get_current_user] = actor_override(role)
                assert client.get(PATH).status_code == 403
        del client.app.dependency_overrides[get_current_user]
        assert client.get(PATH).status_code == 401


@contextmanager
def operations_client(database, schema, extra_routers=()):
    engine = create_async_engine(
        'postgresql+asyncpg://' + database,
        poolclass=NullPool,
        connect_args={'server_settings': {'search_path': schema}},
    )
    conn = SimpleNamespace(async_sessionmaker=async_sessionmaker(engine))
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: conn, provides=DBConnection)
    provider.provide(
        lambda: RecruitmentSessionService(conn), provides=RecruitmentSessionService
    )
    app = create_app(
        container=make_async_container(provider, FastapiProvider()),
        routers=[router, sessions_router, *extra_routers],
    )
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=uid(4), role=Role.HR_MANAGER
    )
    with TestClient(app) as client:
        yield client
