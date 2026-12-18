"""Exercise the production confirmation path against I07 in a disposable schema."""

import json
import os
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import Depends, Request
from sqlactive import DBConnection
from sqlalchemy import create_engine

from modules.auth.presentation.dependencies import get_current_user
from modules.cv.presentation.api.profile_update import require_cv_editor
from modules.dashboard.api import router
from modules.email_cv.models import GmailCvImport, GmailIntakeEvent
from modules.notifications.realtime import manager
from modules.process_intelligence.api import HANDOFF_CHANGED
from modules.recruitment_sessions.manual_upload_session import (
    ManualUploadSessionError,
    ensure_session_accepts_manual_upload,
)
from modules.recruitment_sessions.service import JdError
from modules.recruitment_sessions.sessions_service import RecruitmentSessionService
from modules.users.domain.enums import Role
from tests.process_intelligence.test_operations import (
    DATABASE,
    PATH,
    isolated_client,
    seed_portfolio,
    uid,
)

pytestmark = pytest.mark.skipif(
    os.getenv('PI_SYNTHETIC_TEST') != '1', reason='isolated local PostgreSQL only'
)
SESSIONS = '/api/v1/recruitment-sessions'
OVERVIEW = '/api/v1/dashboard/hr-manager/overview?period=all'


def seed_i07(db):
    assert (
        db.exec_driver_sql('select current_schema()')
        .scalar_one()
        .startswith('ops_test_')
    )
    seed_portfolio(db)
    GmailCvImport.__table__.create(db)
    GmailIntakeEvent.__table__.create(db)
    db.exec_driver_sql("""
        CREATE TABLE candidates(id uuid PRIMARY KEY, deleted_at timestamptz);
        CREATE TABLE cvs(id uuid PRIMARY KEY, candidate_id uuid, recruitment_session_id uuid,
                         status text, interview_schedule text, deleted_at timestamptz);
        CREATE TABLE offers(cv_id uuid, recruitment_session_id uuid, status text, candidate_id uuid);
        CREATE TABLE candidate_emails(session_id uuid, status text);
        UPDATE recruitment_sessions SET status='CLOSED',created_at='2000-01-01',
            updated_at='2000-01-01',sla_due_at=NULL,application_deadline=NULL;
    """)
    for i, name in [(1, 'Mai Anh'), (2, 'Bảo Ngọc'), (3, 'Cẩm Tú'), (6, 'Thu Hà')]:
        db.exec_driver_sql(
            'UPDATE users SET is_active=true,deleted_at=NULL,fullname=%s WHERE id=%s',
            (name, uid(i)),
        )
    names = [
        'Backend Developer',
        'Data Analyst',
        'Frontend Developer',
        'QA Engineer',
        'DevOps Engineer',
        'Business Analyst',
        'Product Designer',
        'Mobile Developer',
        'Data Engineer',
        'Account Executive',
        'IT Support',
        'Product Manager',
    ]
    dataset = json.loads(
        Path(__file__).with_name('i07.json').read_text(encoding='utf8')
    )
    now = datetime.now(UTC)
    for s in dataset['sessions']:
        i = s['sid']
        sid = uid(1000 + i)
        hr = uid({'A': 1, 'B': 2, 'C': 3, 'D': 6}[s['owner']])
        db.exec_driver_sql(
            """
            INSERT INTO job_descriptions(id,role,level,skills,description,required_experience,status,created_by)
            VALUES (%s,%s,'Middle','[]','Test','Test','APPROVED',%s)
        """,
            (sid, names[i - 1], uid(5)),
        )
        db.exec_driver_sql(
            """
            INSERT INTO recruitment_sessions(id,jd_id,intake_code,hiring_manager_id,assigned_hr_id,
                headcount,sla_due_at,created_at,application_deadline)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """,
            (
                sid,
                sid,
                f'P{i:02}',
                uid(5),
                hr,
                s['target'],
                now + timedelta(seconds=s['remaining_s']),
                now - timedelta(seconds=i),
                now + timedelta(seconds=s['remaining_s'] - 86400),
            ),
        )
        for status, count in s['mail'].items():
            for _ in range(count):
                db.exec_driver_sql(
                    'INSERT INTO candidate_emails VALUES(%s,%s)', (sid, status)
                )
        for k, n in enumerate(s['q'] + [s['accepted']]):
            for j in range(n):
                cv = uid(10000 * i + 100 * k + j)
                status = [
                    'ACTIVE',
                    'ACTIVE',
                    'CV_PASSED',
                    'CV_PASSED',
                    'INTERVIEW_PASSED',
                    'INTERVIEW_PASSED',
                    'HIRED',
                ][k]
                db.exec_driver_sql('INSERT INTO candidates VALUES (%s,NULL)', (cv,))
                db.exec_driver_sql(
                    'INSERT INTO cvs VALUES (%s,%s,%s,%s,%s,NULL)',
                    (cv, cv, sid, status, 'scheduled' if k == 3 else None),
                )
                if k < 2:
                    db.execute(
                        GmailCvImport.__table__.insert().values(
                            id=str(cv),
                            mailbox='demo@example.test',
                            message_id=str(cv),
                            part_id='1',
                            sender='test',
                            subject='test',
                            filename='test',
                            s3_key='test',
                            cv_id=cv,
                            cv_file_id=cv,
                            recruitment_session_id=sid,
                            imported_at=now,
                            intake_status='ACCEPTED' if k else 'PENDING_REVIEW',
                        )
                    )
                if k in (5, 6):
                    db.exec_driver_sql(
                        'INSERT INTO offers VALUES(%s,%s,%s,%s)',
                        (cv, sid, 'ACCEPTED' if k == 6 else 'OFFER_SENT', cv),
                    )


@contextmanager
def portfolio():
    schemas = []

    def record(db) -> None:
        schemas.append(db.exec_driver_sql('select current_schema()').scalar_one())

    with isolated_client(record, seed_data=seed_i07, extra_routers=(router,)) as client:
        engine = create_engine('postgresql+psycopg2://' + DATABASE)
        try:
            assert schemas[0].startswith('ops_test_')
            with engine.connect() as db:
                db.exec_driver_sql(
                    "SELECT set_config('search_path',%s,false)", (schemas[0],)
                )
                db.commit()
                yield client, db
        finally:
            engine.dispose()


def proposal(client, session=1002, target=6):
    url = f'{PATH}/{uid(session)}/handoff'
    preview = client.get(url).json()['data']
    choice = next(c for c in preview['choices'] if c['id'] == str(uid(target)))
    assert choice['suggested']
    assert choice['confirmable']
    return url, {'hr_id': choice['id'], 'version': choice['version'], 'reviewed': True}


def preserved(db):
    return [
        db.exec_driver_sql(query).all()
        for query in (
            'SELECT * FROM candidates ORDER BY id',
            'SELECT * FROM cvs ORDER BY id',
            'SELECT * FROM gmail_cv_imports ORDER BY id',
            'SELECT * FROM gmail_intake_events ORDER BY id',
            'SELECT * FROM offers ORDER BY cv_id',
            'SELECT * FROM candidate_emails ORDER BY session_id, status',
        )
    ]


def auth_for(actor):
    return lambda: actor


def assignments(db):
    return (
        db.exec_driver_sql('SELECT * FROM recruitment_sessions ORDER BY id')
        .mappings()
        .all()
    )


@pytest.mark.parametrize(
    ('rank', 'session', 'target'), [(1, 1002, 6), (2, 1001, 6), (3, 1002, 3)]
)
def test_global_handoff(rank, session, target):
    with portfolio() as (client, db), patch.object(manager, 'schedule') as send:
        before = client.get(PATH).json()['data']
        row = before['allocation']['recommendations'][rank - 1]
        assert (row['session_id'], row['id']) == (str(uid(session)), str(uid(target)))
        url, body = proposal(client, session, target)
        original = preserved(db)
        old = assignments(db)
        assert client.post(url, json=body).status_code == 200
        assert client.post(url, json=body).status_code == 409
        assert original == preserved(db)
        for prev, curr in zip(old, assignments(db), strict=True):
            if prev['id'] == uid(session):
                assert curr['updated_at'] != prev['updated_at']
                assert dict(curr) == dict(
                    prev, assigned_hr_id=uid(target), updated_at=curr['updated_at']
                )
            else:
                assert prev == curr
        events = db.exec_driver_sql(
            'SELECT recipient_id,event_type FROM notifications'
        ).all()
        assert sorted(events) == sorted(
            [
                (uid(target), 'SESSION_ASSIGNED'),
                (uid(1), 'SESSION_UNASSIGNED'),
                (uid(5), 'SESSION_UNASSIGNED'),
            ]
        )
        assert sorted(
            (c.args[0], c.args[1]['data']['event_type']) for c in send.call_args_list
        ) == sorted(events)
        after = client.get(PATH).json()['data']
        assert after['context_id'] != before['context_id']
        assert (
            after['allocation']['recommendations']
            != before['allocation']['recommendations']
        )
        assert {r['id']: r['sessions'] for r in after['staff']}[str(uid(1))] == 5
        overview = client.get(OVERVIEW).json()['data']['sessions']
        assert (
            next(r for r in overview if r['id'] == str(uid(session)))[
                'assigned_hr_name'
            ]
            == row['name']
        )
        if rank == 1:
            detail = f'{SESSIONS}/{uid(session)}'
            decision = f'{detail}/cvs/{uid(20000)}/decision'
            for actor_id, allowed in [(1, False), (target, True)]:
                actor = SimpleNamespace(role=Role.HR, id=uid(actor_id))
                client.app.dependency_overrides[get_current_user] = auth_for(actor)
                listing = client.get(SESSIONS).json()['data']['items']
                assert any(r['id'] == str(uid(session)) for r in listing) == allowed
                assert client.get(detail).status_code == (200 if allowed else 404)
                response = client.post(decision, json={'action': 'approve'})
                assert response.status_code == (200 if allowed else 404)
            assert db.exec_driver_sql(
                'SELECT actor_id FROM gmail_intake_events'
            ).scalar_one() == uid(target)


def test_local_suggestion_outside_global_top_three():
    with portfolio() as (client, db):
        url, body = proposal(client, 1001, 3)
        old = assignments(db)
        assert client.post(url, json=body).status_code == 409
        assert client.post(url, json={**body, 'rank': 1}).status_code == 422
        assert assignments(db) == old


@pytest.mark.parametrize(
    'change',
    [
        "UPDATE users SET is_active=false WHERE username='user6'",
        "UPDATE users SET is_active=false WHERE username='user1'",
        "UPDATE recruitment_sessions SET status='CLOSED' WHERE intake_code='P02'",
        "UPDATE recruitment_sessions SET assigned_hr_id=(SELECT id FROM users WHERE username='user3') WHERE intake_code='P02'",
        "INSERT INTO candidate_emails SELECT id,'SENDING' FROM recruitment_sessions WHERE intake_code='P02'",
        "INSERT INTO candidate_emails SELECT id,'UNKNOWN' FROM recruitment_sessions WHERE intake_code='P02'",
        "INSERT INTO candidate_emails SELECT id,'DRAFT' FROM recruitment_sessions WHERE intake_code='P05'",
    ],
)
def test_stale_context(change):
    with portfolio() as (client, db):
        url, body = proposal(client)
        assert db.exec_driver_sql(change).rowcount == 1
        db.commit()
        old = assignments(db)
        response = client.post(url, json=body)
        assert response.status_code == 409
        assert HANDOFF_CHANGED in response.text
        assert assignments(db) == old
        assert not db.exec_driver_sql('SELECT * FROM notifications').all()
        if 'P05' in change:
            assert proposal(client)[1]['version'] != body['version']


def test_rollback_after_notification_insert():
    with portfolio() as (client, db), patch.object(manager, 'schedule') as send:
        url, body = proposal(client)
        old = assignments(db)
        with patch.object(
            RecruitmentSessionService,
            '_compute_counts',
            side_effect=JdError(500, 'test'),
        ):
            assert client.post(url, json=body).status_code == 500
        assert assignments(db) == old
        assert not db.exec_driver_sql('SELECT * FROM notifications').all()
        send.assert_not_called()


def test_hr_write_access_follows_handoff():
    with portfolio() as (client, _):
        # Probe the same dependencies without uploading a file or starting extraction.
        @client.app.get('/test-access/{id_}')
        async def access(actor=Depends(require_cv_editor)) -> str:
            return str(actor.id)

        @client.app.get('/test-upload')
        async def upload(request: Request, actor=Depends(get_current_user)) -> int:
            conn = await request.state.dishka_container.get(DBConnection)
            try:
                await ensure_session_accepts_manual_upload(
                    conn, uid(1002), actor_id=actor.id
                )
            except ManualUploadSessionError as error:
                return error.status_code
            return 200

        manager_auth = client.app.dependency_overrides[get_current_user]

        def check(owner, other) -> None:
            for i in [owner, other, 4, 5]:
                role = {4: Role.HR_MANAGER, 5: Role.HIRING_MANAGER}.get(i, Role.HR)
                actor = SimpleNamespace(role=role, id=uid(i))
                client.app.dependency_overrides[get_current_user] = auth_for(actor)
                assert client.get(f'/test-access/{uid(20000)}').status_code == (
                    404 if i == other else 200
                )
                assert client.get('/test-upload').json() == (403 if i == other else 200)
            client.app.dependency_overrides[get_current_user] = manager_auth

        check(1, 6)
        url, body = proposal(client)
        assert client.post(url, json=body).status_code == 200
        check(6, 1)


def test_reviewable_mail_and_sent_history_survive_handoff():
    with portfolio() as (client, db):
        for status in ['DRAFT', 'QUEUED', 'FAILED', 'SENT']:
            db.exec_driver_sql(
                'INSERT INTO candidate_emails VALUES(%s,%s)', (uid(1002), status)
            )
        db.commit()
        original = preserved(db)
        url, body = proposal(client)
        plan = client.get(url).json()['data']
        assert plan['pending_mail'] == {'DRAFT': 1, 'QUEUED': 1, 'FAILED': 1}
        assert client.post(url, json=body).status_code == 200
        assert preserved(db) == original
