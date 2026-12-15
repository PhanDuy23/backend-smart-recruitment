"""Opt-in PostgreSQL fixture for the handoff preview and confirmation."""

import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import create_engine

from modules.auth.presentation.dependencies import get_current_user
from modules.users.domain.enums import Role
from tests.process_intelligence.test_operations import (
    DATABASE,
    PATH,
    actor_override,
    operations_client,
    seed,
    uid,
)


def seed_handoff(db, mail_status):
    db.exec_driver_sql(
        'UPDATE recruitment_sessions SET assigned_hr_id=NULL WHERE id=%s', (uid(10),)
    )
    db.exec_driver_sql(
        'INSERT INTO candidate_emails(session_id,status) VALUES(%s,%s)',
        (uid(14), mail_status),
    )
    for sid in (14, 12):
        for n in range(8):
            cv = sid * 100 + n
            db.exec_driver_sql(
                "INSERT INTO cvs VALUES (%s,1,%s,'ACTIVE',NULL,NULL)", (cv, uid(sid))
            )
            db.exec_driver_sql(
                """INSERT INTO gmail_cv_imports(cv_id,recruitment_session_id,intake_status,screening_result)
                VALUES (%s,%s,%s,'PENDING')""",
                (cv, uid(sid), 'ACCEPTED' if n < 5 else 'PENDING_REVIEW'),
            )


@contextmanager
def demo_client(mail_status='QUEUED'):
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
            seed_handoff(db, mail_status)
        with operations_client(prefix + name, 'public') as client:
            yield client
    finally:
        demo.dispose()
        with admin.connect() as db:
            db.exec_driver_sql('DROP DATABASE ' + name)
        admin.dispose()


@pytest.mark.skipif(
    os.getenv('PI_SYNTHETIC_TEST') != '1', reason='isolated local PostgreSQL only'
)
def test_handoff_preview_and_confirm():
    with demo_client() as client:
        status = client.get(PATH).json()['data']
        assert status['allocation']['status'] == 'review_transfer'
        proposals = status['allocation']['recommendations']
        assert proposals[0]['session_id'] == str(uid(12))
        recommendation = next(
            row for row in proposals if row['session_id'] == str(uid(14))
        )
        assert recommendation['rank'] > 1
        assert recommendation['id'] == str(uid(2))
        assert recommendation['improvement'] > 0
        assert any(
            row['id'] == str(uid(14)) and row['allocation_recommended']
            for row in status['alerts']
        )
        url = PATH + '/' + str(uid(14)) + '/handoff'
        plan = client.get(url).json()['data']
        assert plan['pending_mail'] == {'QUEUED': 1}
        c = plan['choices'][0]
        assert c['suggested'] is True
        assert c['improvement'] == recommendation['improvement']
        assert c['before']['score'] == 0
        assert c['after']['score'] > 0
        assert c['spread_after'] < plan['spread_before']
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


@pytest.mark.skipif(
    os.getenv('PI_SYNTHETIC_TEST') != '1', reason='isolated local PostgreSQL only'
)
def test_sending_email_blocks_handoff_even_after_review():
    with demo_client(mail_status='SENDING') as client:
        data = client.get(PATH).json()['data']
        assert all(
            row['session_id'] != str(uid(14))
            for row in data['allocation']['recommendations']
        )
        url = PATH + '/' + str(uid(14)) + '/handoff'
        plan = client.get(url).json()['data']
        choice = plan['choices'][0]
        assert not choice['suggested']
        assert not choice['confirmable']
        assert choice['blockers'] == ['unresolved_outbound_email']
        assert (
            client.post(
                url,
                json={
                    'hr_id': choice['id'],
                    'version': choice['version'],
                    'reviewed': True,
                },
            ).status_code
            == 409
        )
        assert client.get(url).json()['data']['session']['assigned_hr_id'] == str(
            uid(1)
        )
