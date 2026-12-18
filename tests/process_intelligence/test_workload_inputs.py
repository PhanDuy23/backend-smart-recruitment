"""Allocation inputs from public APIs on a disposable PostgreSQL test schema."""

import os
from datetime import UTC, datetime, timedelta, timezone

import pytest

from modules.cv.domain.enums import CvStatus
from modules.cv.infrastructure.persistence.models.tables.candidate import CandidateModel
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.cv.infrastructure.persistence.models.tables.cv_file import CvFileModel
from modules.cv.infrastructure.persistence.models.tables.cv_level import CvLevelModel
from modules.dashboard.api import router as dashboard_router
from modules.email_cv.models import CandidateEmail, GmailCvImport
from modules.offers.models import OfferModel
from modules.process_intelligence.operations import deadline_status
from modules.process_intelligence.workload_scoring import criteria
from tests.process_intelligence.test_operations import (
    PATH,
    isolated_client,
    seed_portfolio,
    uid,
)

SESSIONS = '/api/v1/recruitment-sessions'
postgres = pytest.mark.skipif(
    os.getenv('PI_SYNTHETIC_TEST') != '1', reason='isolated local PostgreSQL only'
)


@pytest.mark.parametrize(
    ('days', 'us', 'expected'),
    [
        (0, -1, 'overdue'),
        (0, 0, 'urgent'),
        (2, 0, 'urgent'),
        (2, 1, 'near'),
        (5, 0, 'near'),
        (5, 1, None),
    ],
)
def test_deadline_instant_across_timezones(days, us, expected):
    now = datetime(2026, 12, 31, 18, tzinfo=UTC)
    due = now + timedelta(days=days, microseconds=us)
    local = due.astimezone(timezone(timedelta(hours=7)))
    assert deadline_status(local, now, 1) == expected
    assert deadline_status(due.replace(tzinfo=None), now, 1) == expected
    assert deadline_status(local, now, 0) is None
    assert deadline_status(None, now, 2) is None


def _snapshot(client) -> dict:
    response = client.get(PATH)
    assert response.status_code == 200, response.text
    return response.json()['data']


def _session(data, i) -> dict:
    return next(s for s in data['sessions'] if s['id'] == str(uid(i)))


@postgres
def test_offer_progress_matches_session_list_and_detail():
    def prepare(db) -> None:
        db.exec_driver_sql('UPDATE recruitment_sessions SET hired_count=99')
        # Only CV 7 (duplicated) in the original fixture qualifies for session 10.
        # CV 11 belongs to a deleted candidate, 12 is deleted and 20 belongs to 13.
        db.exec_driver_sql(
            """INSERT INTO offers VALUES
            (11,%s,'ACCEPTED',2),(12,%s,'ACCEPTED',1),(404,%s,'ACCEPTED',1)""",
            (uid(10),) * 3,
        )
        db.exec_driver_sql(
            """INSERT INTO cvs VALUES
            (30,1,%s,'ACTIVE',NULL,NULL),(31,1,%s,'HIRED',NULL,NULL)""",
            (uid(12), uid(12)),
        )
        db.exec_driver_sql(
            "INSERT INTO gmail_cv_imports VALUES (30,%s,'ACCEPTED','PENDING')",
            (uid(12),),
        )

    with isolated_client(prepare) as client:
        data = _snapshot(client)
        items = client.get(SESSIONS).json()['data']['items']
        for sid, count in [(10, 1), (12, 0), (13, 1)]:
            session = _session(data, sid)
            item = next(row for row in items if row['id'] == session['id'])
            detail = client.get(f'{SESSIONS}/{uid(sid)}').json()['data']
            assert (
                session['accepted']
                == item['hired_count']
                == detail['hired_count']
                == count
            )
        assert _session(data, 12)['queues']['screen'] == 1
        assert _session(data, 13)['missing'] == 0
        assert _session(data, 13)['deadline'] is None
        assert _session(data, 14)['deadline'] is None


@postgres
def test_whole_workload_excludes_terminal_and_counts_each_cv_once():
    def prepare(db) -> None:
        # Session 10 contains legacy orphans and stays visible, without an owner.
        db.exec_driver_sql(
            'UPDATE recruitment_sessions SET assigned_hr_id=NULL WHERE id=%s',
            (uid(10),),
        )
        for i, status, schedule in [
            (30, 'DRAFT', None),
            (31, 'ACTIVE', None),
            (32, 'ACTIVE', ' \t '),
            (33, 'CV_PASSED', 'booked'),
            (34, 'INTERVIEW_PASSED', None),
            (35, 'INTERVIEW_PASSED', None),
            (36, 'ARCHIVED', None),
            (37, 'CV_FAILED', None),
            (38, 'INTERVIEW_FAILED', None),
            (39, 'HIRED', None),
            (40, 'ACTIVE', None),
            (41, 'ACTIVE', None),
            (42, 'INTERVIEW_PASSED', None),
            (43, 'INTERVIEW_PASSED', None),
        ]:
            db.exec_driver_sql(
                'INSERT INTO cvs VALUES (%s,1,%s,%s,%s,NULL)',
                (i, uid(12), status, schedule),
            )
        for i, intake, screening in [
            (30, 'PENDING_REVIEW', 'PENDING'),
            (31, 'ACCEPTED', 'PENDING'),
            (32, 'ACCEPTED', 'PASSED'),
            (34, 'ACCEPTED', 'PASSED'),
            (35, 'ACCEPTED', 'PASSED'),
            (40, 'INVALID', 'PENDING'),
            (41, 'ACCEPTED', 'REJECTED'),
        ]:
            for _ in range(2):
                db.exec_driver_sql(
                    'INSERT INTO gmail_cv_imports VALUES (%s,%s,%s,%s)',
                    (i, uid(12), intake, screening),
                )
        for i, status in [
            (34, 'OFFER_SET'),
            (35, 'OFFER_SENT'),
            (42, 'CANCELLED'),
            (43, 'REJECTED'),
        ]:
            for _ in range(2):
                db.exec_driver_sql(
                    'INSERT INTO offers VALUES (%s,%s,%s,1)', (i, uid(12), status)
                )

    with isolated_client(prepare) as client:
        data = _snapshot(client)
        source, idle = data['staff']
        assert _session(data, 10)['needs_hr']
        assert _session(data, 11)['needs_hr']  # locked owner
        assert _session(data, 12)['queues'] == dict.fromkeys(
            ['intake', 'screen', 'schedule', 'interview', 'offer', 'reply'], 1
        )
        assert criteria(source) == {
            'sessions': 3,
            'waiting_cvs': 6,
            'sla_pressure': 1,
            'missing': 3,
        }
        assert source['score'] == 100
        assert idle['score'] == idle['sessions'] == 0
        assert data['allocation']['recommendations']
        assert data['new_session_candidates'] == [idle['id']]
        assert {
            r['id'] for r in client.get(SESSIONS + '/options').json()['data']['hrs']
        } == {source['id'], idle['id']}


@postgres
def test_conflicting_data_does_not_hide_behind_advanced_status():
    def prepare(db) -> None:
        db.exec_driver_sql(
            'UPDATE recruitment_sessions SET assigned_hr_id=NULL WHERE id=%s',
            (uid(10),),
        )
        db.exec_driver_sql(
            """INSERT INTO cvs VALUES
            (30,1,%s,'CV_PASSED',NULL,NULL),
            (31,1,%s,'INTERVIEW_PASSED',NULL,NULL),
            (32,1,%s,'CV_FAILED',NULL,NULL),
            (33,1,%s,'ACTIVE',NULL,NULL),
            (34,1,%s,'ACTIVE',NULL,NULL),
            (35,1,%s,'CV_PASSED',NULL,NULL),
            (36,1,%s,'ACTIVE',NULL,NULL),
            (37,1,%s,'DRAFT',NULL,NULL),
            (38,99,%s,'CV_PASSED',NULL,NULL)""",
            (uid(12),) * 9,
        )
        db.exec_driver_sql(
            """INSERT INTO gmail_cv_imports VALUES
            (30,%s,'ACCEPTED','PASSED'),(30,%s,'INVALID','PENDING'),
            (31,%s,'ACCEPTED','REJECTED'),
            (35,%s,'ACCEPTED',NULL),
            (36,%s,'PENDING_REVIEW','PASSED'),
            (37,%s,'ACCEPTED','PENDING'),(37,%s,'ACCEPTED','PENDING')""",
            (uid(12),) * 5 + (uid(14),) * 2,
        )
        db.exec_driver_sql(
            """INSERT INTO offers VALUES
            (32,%s,'OFFER_SENT',1),(33,%s,'ACCEPTED',1),
            (33,%s,'CANCELLED',1),(34,%s,'ACCEPTED',2)""",
            (uid(12),) * 4,
        )

    with isolated_client(prepare) as client:
        data = _snapshot(client)
        row = _session(data, 12)
        assert row['accepted'] == 0
        assert row['unknown'] == 9
        assert sum(row['queues'].values()) == 0
        assert _session(data, 14)['unmatched'] == 1
        assert all(hr['score'] is None for hr in data['staff'])
        assert data['allocation']['spread_before'] is None
        assert data['allocation']['status'] == 'insufficient_data'
        assert not data['allocation']['recommendations']


@postgres
@pytest.mark.parametrize('size', [0, 1, 2])
def test_staff_scope_and_empty_portfolio(size):
    def prepare(db) -> None:
        db.exec_driver_sql(
            "UPDATE users SET is_active=false WHERE role='HR' AND id > %s",
            (uid(size),),
        )
        db.exec_driver_sql("UPDATE recruitment_sessions SET status='CLOSED'")

    with isolated_client(prepare) as client:
        data = _snapshot(client)
        assert data['sessions'] == data['alerts'] == []
        assert len(data['staff']) == size
        assert all(hr['score'] == 0 for hr in data['staff'])
        assert data['allocation']['spread_before'] == (0 if size else None)
        assert data['allocation']['status'] == 'keep_assignment'
        assert not data['allocation']['recommendations']


@postgres
@pytest.mark.parametrize('size', [0, 1])
def test_no_receiver_with_open_sessions(size):
    def prepare(db) -> None:
        db.exec_driver_sql(
            "UPDATE users SET is_active=false WHERE role='HR' AND id > %s",
            (uid(size),),
        )
        db.exec_driver_sql(
            'UPDATE recruitment_sessions SET assigned_hr_id=NULL WHERE id=%s',
            (uid(10),),
        )

    with isolated_client(prepare) as client:
        data = _snapshot(client)
        assert not data['allocation']['recommendations']
        assert data['allocation']['status'] == 'keep_assignment'
        assert len(data['staff']) == size
        if size:
            assert data['staff'][0]['sessions'] == 3
            assert data['staff'][0]['score'] == data['allocation']['spread_before'] == 0
        else:
            assert all(s['needs_hr'] for s in data['sessions'])
            assert data['allocation']['spread_before'] is None


@postgres
def test_allocation_includes_sessions_beyond_first_page():
    def prepare(db) -> None:
        db.exec_driver_sql(
            """INSERT INTO recruitment_sessions(jd_id, hiring_manager_id, assigned_hr_id)
            SELECT %s, %s, %s FROM generate_series(1,101)""",
            (uid(14), uid(5), uid(2)),
        )
        db.exec_driver_sql(
            'UPDATE recruitment_sessions SET assigned_hr_id=%s WHERE id=%s',
            (uid(6), uid(10)),
        )

    with isolated_client(prepare) as client:
        data = _snapshot(client)
        page = client.get(SESSIONS + '?status=OPEN&page_size=100').json()['data']
        assert len(page['items']) == 100
        assert len(data['sessions']) == page['total'] == 106
        assert _session(data, 10)['needs_hr']  # deleted owner
        assert data['staff'][1]['sessions'] == data['staff'][1]['missing'] == 101


@postgres
def test_dashboard_and_allocation_with_real_uuid_enum_and_offer_constraints():
    def prepare(db) -> None:
        seed_portfolio(db)
        models = [
            CvLevelModel,
            CandidateModel,
            CvModel,
            CvFileModel,
            GmailCvImport,
            CandidateEmail,
            OfferModel,
        ]
        CvModel.metadata.create_all(db, tables=[model.__table__ for model in models])
        # Two OPEN sessions. One met its target. Only the other has an intake deadline.
        db.exec_driver_sql(
            "UPDATE recruitment_sessions SET status='CLOSED' WHERE id NOT IN (%s,%s)",
            (uid(13), uid(14)),
        )
        db.exec_driver_sql(
            'UPDATE recruitment_sessions SET application_deadline=NULL WHERE id=%s',
            (uid(13),),
        )
        db.execute(
            CandidateModel.__table__.insert().values(id=uid(100), full_name='Test')
        )
        for i, sid, status in [
            (101, 13, CvStatus.HIRED),
            (102, 14, CvStatus.CV_PASSED),
        ]:
            db.execute(
                CvModel.__table__.insert().values(
                    id=uid(i),
                    candidate_id=uid(100),
                    recruitment_session_id=uid(sid),
                    status=status,
                    title='Test',
                )
            )
        db.execute(
            OfferModel.__table__.insert().values(
                cv_id=uid(101),
                candidate_id=uid(100),
                recruitment_session_id=uid(13),
                status='ACCEPTED',
            )
        )

    with isolated_client(
        seed_data=prepare, extra_routers=(dashboard_router,)
    ) as client:
        data = _snapshot(client)
        assert _session(data, 13)['accepted'] == 1
        assert _session(data, 14)['queues']['schedule'] == 1
        assert not data['alerts']
        assert criteria(data['staff'][0]) == {
            'sessions': 2,
            'waiting_cvs': 1,
            'sla_pressure': 0,
            'missing': 1,
        }
        dashboard = client.get('/api/v1/dashboard/hr-manager/workload')
        assert dashboard.status_code == 200, dashboard.text
        tasks = {item['kind']: item for item in dashboard.json()['data']['tasks']}
        assert tasks['SESSION_DEADLINE']['count'] == 1
        assert tasks['SESSION_DEADLINE']['priority'] == 1
        assert 'HR_ASSIGNMENT_REQUIRED' not in tasks
