"""Period aggregates against disposable PostgreSQL only."""

import os

import pytest
from sqlalchemy import create_engine

from modules.auth.presentation.dependencies import get_current_user
from modules.dashboard.api import router
from modules.recruitment_sessions.models import JobDescriptionModel
from modules.users.domain.enums import Role
from tests.process_intelligence.test_operations import (
    DATABASE,
    PATH,
    actor_override,
    isolated_client,
    uid,
)

pytestmark = pytest.mark.skipif(
    os.getenv('PI_SYNTHETIC_TEST') != '1', reason='isolated PostgreSQL only'
)
URL = '/api/v1/dashboard/hr-manager/overview'


def test_overview_scopes_and_pages():
    def prepare(db) -> None:
        db.exec_driver_sql(
            """INSERT INTO recruitment_sessions(jd_id,hiring_manager_id)
            SELECT %s,%s FROM generate_series(1,101)""",
            (uid(10), uid(5)),
        )
        db.exec_driver_sql(
            """INSERT INTO job_descriptions(role,level,skills,description,required_experience,status,created_by)
             SELECT 'Test','Junior','[]','test','test','COMPLETED',%s FROM generate_series(1,101)""",
            (uid(5),),
        )
        db.execute(
            JobDescriptionModel.__table__.update()
            .where(JobDescriptionModel.id == uid(16))
            .values(status='PENDING_COMPLETION')
        )
        db.exec_driver_sql(
            """UPDATE recruitment_sessions SET created_at='2000-01-01',updated_at='2000-01-01',
             sla_due_at='2000-01-02', application_deadline=NULL WHERE id=%s""",
            (uid(15),),
        )

    with isolated_client(prepare, extra_routers=(router,)) as client:
        data = client.get(URL + '?period=all').json()['data']
        assert data['counts'] == {
            'all': 107,
            'active': 103,
            'completed': 2,
            'expiring': 1,
            'missed': 1,
            'pending_jds': 102,
        }
        assert len(data['progress']) == 6
        assert len(data['sessions']) == data['page_size'] == 20
        assert not data['jobs']
        assert (
            len(client.get(URL + '?period=all&page=6').json()['data']['sessions']) == 7
        )
        assert (
            len(
                client.get(URL + '?period=all&group=pending_jds&page=6').json()['data'][
                    'jobs'
                ]
            )
            == 2
        )
        for period in ('week', 'month', 'year'):
            assert (
                client.get(URL, params={'period': period}).json()['data']['counts'][
                    'all'
                ]
                == 106
            )
        snapshot = client.get(PATH).json()['data']
        opened = {s['id']: s for s in snapshot['sessions']}
        for group in ('expiring', 'completed', 'missed'):
            subset = client.get(URL, params={'period': 'all', 'group': group}).json()[
                'data'
            ]['sessions']
            assert len(subset) == data['counts'][group]
            for item in subset:
                assert item['bucket'] == group
                if item['status'] == 'OPEN':
                    assert item['deadline'] == opened[item['id']]['deadline']
                    assert item['hired_count'] == opened[item['id']]['accepted']
        assert client.get(URL + '?page=0').status_code == 422
        assert client.get(URL + '?group=unexpected').status_code == 422
        client.app.dependency_overrides[get_current_user] = actor_override(Role.HR)
        assert client.get(URL).status_code == 403


def test_progress_comes_from_offer_not_manual_intake_or_interview():
    def prepare(db) -> None:
        db.exec_driver_sql(
            """INSERT INTO cvs VALUES (90,1,%s,'INTERVIEW_PASSED',NULL,NULL),
            (91,1,%s,'ACTIVE',NULL,NULL),(92,1,%s,'CV_PASSED',NULL,NULL)""",
            (uid(12),) * 3,
        )
        db.exec_driver_sql(
            """INSERT INTO gmail_cv_imports VALUES (90,%s,'ACCEPTED','PASSED'),
            (91,%s,'ACCEPTED','PENDING'),(92,%s,'ACCEPTED','PASSED')""",
            (uid(12),) * 3,
        )
        db.exec_driver_sql(
            "UPDATE recruitment_sessions SET sla_due_at=now()-interval '1 second' WHERE id IN (%s,%s)",
            (uid(12), uid(13)),
        )

    with isolated_client(prepare, extra_routers=(router,)) as client:
        sessions = {
            row['id']: row
            for row in client.get(URL + '?period=all').json()['data']['sessions']
        }
        assert sessions[str(uid(12))]['hired_count'] == 0
        assert sessions[str(uid(12))]['deadline'] == 'overdue'
        assert sessions[str(uid(13))]['hired_count'] == 1
        assert sessions[str(uid(13))]['deadline'] is None
        assert sessions[str(uid(14))]['deadline'] is None


def test_empty_period():
    def prepare(db) -> None:
        db.exec_driver_sql("""UPDATE recruitment_sessions SET created_at='2000-01-01', updated_at='2000-01-01',
             sla_due_at=NULL,application_deadline=NULL""")

    with isolated_client(prepare, extra_routers=(router,)) as client:
        result = client.get(URL).json()['data']
        assert not any(result['counts'].values())
        assert result['progress'] == result['sessions'] == result['jobs'] == []


def test_offer_change_refreshes_all_progress_read_models():
    # Only the transaction under test writes these synthetic rows.
    schemas = []

    def prepare(db) -> None:
        schemas.append(db.exec_driver_sql('select current_schema()').scalar_one())
        db.exec_driver_sql(
            "INSERT INTO cvs VALUES (90,1,%s,'INTERVIEW_PASSED',NULL,NULL)", (uid(12),)
        )
        db.exec_driver_sql(
            "INSERT INTO offers VALUES (90,%s,'OFFER_SENT',1)", (uid(12),)
        )

    with isolated_client(prepare, extra_routers=(router,)) as client:

        def check(expected: int) -> None:
            key = str(uid(12))
            overview = client.get(URL + '?period=all').json()['data']['sessions']
            snapshot = client.get(PATH).json()['data']['sessions']
            listing = client.get('/api/v1/recruitment-sessions').json()['data']['items']
            detail = client.get('/api/v1/recruitment-sessions/' + key).json()['data']
            assert next(r for r in snapshot if r['id'] == key)['accepted'] == expected
            assert (
                next(r for r in overview if r['id'] == key)['hired_count'] == expected
            )
            assert next(r for r in listing if r['id'] == key)['hired_count'] == expected
            assert detail['hired_count'] == expected

        check(0)
        engine = create_engine('postgresql+psycopg2://' + DATABASE)
        try:
            with engine.begin() as db:
                assert schemas[0].startswith('ops_test_')
                db.exec_driver_sql(
                    "SELECT set_config('search_path',%s,true)", (schemas[0],)
                )
                assert (
                    db.exec_driver_sql(
                        "UPDATE offers SET status='ACCEPTED' WHERE cv_id=90"
                    ).rowcount
                    == 1
                )
            check(1)
        finally:
            engine.dispose()
