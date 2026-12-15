from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from dishka import Provider, Scope, make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.testclient import TestClient
from sqlactive import DBConnection
from sqlalchemy import insert
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from core.app import create_app
from modules.auth.presentation.dependencies import get_current_user
from modules.cv.domain.enums import CvProcessingStatus, CvStatus
from modules.cv.infrastructure.persistence.models.tables.candidate import (
    CandidateModel,
)
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.dashboard.api import router
from modules.dashboard.reports import hr_kpi_report, month_window
from modules.email_cv.models import CandidateEmail, GmailCvImport
from modules.offers.models import OfferModel
from modules.recruitment_sessions.models import (
    JobDescriptionModel,
    RecruitmentSessionModel,
)
from modules.users.domain.enums import Gender, Role
from modules.users.infrastructure.persistence.models.orm import UserModel


def test_month_window_uses_vietnam_timezone():
    # 2026-11-30 17:00 UTC is already 2026-12-01 00:00 in Asia/Ho_Chi_Minh.
    label, start, end = month_window(
        '2026-12', datetime(2026, 12, 15, tzinfo=UTC)
    )
    assert label == '2026-12'
    assert start == datetime(2026, 11, 30, 17, 0, tzinfo=UTC)
    assert end == datetime(2026, 12, 31, 17, 0, tzinfo=UTC)

    default_label, _, _ = month_window(
        None, datetime(2026, 11, 30, 18, 0, tzinfo=UTC)
    )
    assert default_label == '2026-12'

    with pytest.raises(ValueError):
        month_window('2026-13', datetime(2026, 12, 1, tzinfo=UTC))


@pytest.mark.asyncio
async def test_kpi_report_aggregates_by_month_and_hr(tmp_path):
    engine = create_async_engine(
        'sqlite+aiosqlite:///' + (tmp_path / 'kpi_report.db').as_posix()
    )
    tables = [
        model.__table__
        for model in (
            UserModel,
            JobDescriptionModel,
            RecruitmentSessionModel,
            CandidateModel,
            CvModel,
            GmailCvImport,
            CandidateEmail,
            OfferModel,
        )
    ]
    try:
        async with engine.begin() as db:
            await db.run_sync(
                lambda sync: UserModel.metadata.create_all(sync, tables=tables)
            )
        factory = async_sessionmaker(engine, expire_on_commit=False)
        hr1_id, hr2_id = uuid4(), uuid4()
        jd_id, s1_id, s2_id = uuid4(), uuid4(), uuid4()
        dec_ts_aware = datetime(2026, 12, 10, 5, 0, tzinfo=UTC)
        dec_ts_naive = dec_ts_aware.replace(tzinfo=None)
        nov_ts_aware = datetime(2026, 11, 15, 5, 0, tzinfo=UTC)
        nov_ts_naive = nov_ts_aware.replace(tzinfo=None)

        async with factory() as db, db.begin():
            await db.execute(
                insert(UserModel).values(
                    [
                        {
                            'id': hr1_id,
                            'username': 'hr1',
                            'fullname': 'Nguyen HR 1',
                            'email': 'hr1@example.com',
                            'password': uuid4().hex,
                            'gender': Gender.FEMALE,
                            'role': Role.HR,
                        },
                        {
                            'id': hr2_id,
                            'username': 'hr2',
                            'fullname': 'Tran HR 2',
                            'email': 'hr2@example.com',
                            'password': uuid4().hex,
                            'gender': Gender.MALE,
                            'role': Role.HR,
                        },
                    ]
                )
            )
            await db.execute(
                insert(JobDescriptionModel).values(
                    id=jd_id,
                    role='Backend',
                    level='Junior',
                    skills=[],
                    description='JD',
                    required_experience='',
                    status='APPROVED',
                    created_by=hr1_id,
                )
            )
            await db.execute(
                insert(RecruitmentSessionModel).values(
                    [
                        {
                            'id': s1_id,
                            'jd_id': jd_id,
                            'hiring_manager_id': hr1_id,
                            'assigned_hr_id': hr1_id,
                            'headcount': 2,
                            'status': 'OPEN',
                        },
                        {
                            'id': s2_id,
                            'jd_id': jd_id,
                            'hiring_manager_id': hr2_id,
                            'assigned_hr_id': hr2_id,
                            'headcount': 1,
                            'status': 'OPEN',
                        },
                    ]
                )
            )

            c1, c2, c3, c_nov, c_del = uuid4(), uuid4(), uuid4(), uuid4(), uuid4()
            await db.execute(
                insert(CandidateModel).values(
                    [
                        {'id': c1, 'full_name': 'Cand 1', 'email': 'c1@e.com'},
                        {'id': c2, 'full_name': 'Cand 2', 'email': 'c2@e.com'},
                        {'id': c3, 'full_name': 'Cand 3', 'email': 'c3@e.com'},
                        {'id': c_nov, 'full_name': 'Cand Nov', 'email': 'cn@e.com'},
                        {'id': c_del, 'full_name': 'Cand Del', 'email': 'cd@e.com'},
                    ]
                )
            )

            cv1, cv2, cv3, cv_nov, cv_del = uuid4(), uuid4(), uuid4(), uuid4(), uuid4()
            await db.execute(
                insert(CvModel).values(
                    [
                        {
                            'id': cv1,
                            'candidate_id': c1,
                            'recruitment_session_id': s1_id,
                            'title': 'CV 1',
                            'processing_status': CvProcessingStatus.COMPLETED,
                            'status': CvStatus.HIRED,
                            'interview_schedule': '10:00 12/12/2026',
                            'created_at': dec_ts_naive,
                            'updated_at': dec_ts_naive,
                            'deleted_at': None,
                        },
                        {
                            'id': cv2,
                            'candidate_id': c2,
                            'recruitment_session_id': s1_id,
                            'title': 'CV 2',
                            'processing_status': CvProcessingStatus.COMPLETED,
                            'status': CvStatus.INTERVIEW_FAILED,
                            'interview_schedule': '14:00 12/12/2026',
                            'created_at': dec_ts_naive,
                            'updated_at': dec_ts_naive,
                            'deleted_at': None,
                        },
                        {
                            'id': cv3,
                            'candidate_id': c3,
                            'recruitment_session_id': s2_id,
                            'title': 'CV 3',
                            'processing_status': CvProcessingStatus.COMPLETED,
                            'status': CvStatus.CV_PASSED,
                            'interview_schedule': None,
                            'created_at': dec_ts_naive,
                            'updated_at': dec_ts_naive,
                            'deleted_at': None,
                        },
                        {
                            'id': cv_nov,
                            'candidate_id': c_nov,
                            'recruitment_session_id': s1_id,
                            'title': 'CV Nov',
                            'processing_status': CvProcessingStatus.COMPLETED,
                            'status': CvStatus.HIRED,
                            'interview_schedule': None,
                            'created_at': nov_ts_naive,
                            'updated_at': nov_ts_naive,
                            'deleted_at': None,
                        },
                        {
                            'id': cv_del,
                            'candidate_id': c_del,
                            'recruitment_session_id': s1_id,
                            'title': 'CV Deleted',
                            'processing_status': CvProcessingStatus.COMPLETED,
                            'status': CvStatus.HIRED,
                            'interview_schedule': None,
                            'created_at': dec_ts_naive,
                            'updated_at': dec_ts_naive,
                            'deleted_at': dec_ts_naive,
                        },
                    ]
                )
            )

            await db.execute(
                insert(CandidateEmail).values(
                    [
                        {
                            'id': uuid4(),
                            'cv_id': cv1,
                            'session_id': s1_id,
                            'kind': 'INTERVIEW_INVITATION',
                            'idempotency_key': uuid4(),
                            'mailbox': 'hr@c.com',
                            'recipient': 'c1@e.com',
                            'subject': 'Invite',
                            'body': 'Hi',
                            'requested_by': hr1_id,
                            'status': 'SENT',
                            'rfc_message_id': uuid4().hex,
                            'sent_at': dec_ts_aware,
                        },
                        {
                            'id': uuid4(),
                            'cv_id': cv1,
                            'session_id': s1_id,
                            'kind': 'CV_PASSED',
                            'idempotency_key': uuid4(),
                            'mailbox': 'hr@c.com',
                            'recipient': 'c1@e.com',
                            'subject': 'Pass',
                            'body': 'Hi',
                            'requested_by': hr1_id,
                            'status': 'SENT',
                            'rfc_message_id': uuid4().hex,
                            'sent_at': dec_ts_aware,
                        },
                        {
                            'id': uuid4(),
                            'cv_id': cv3,
                            'session_id': s2_id,
                            'kind': 'CV_PASSED',
                            'idempotency_key': uuid4(),
                            'mailbox': 'hr@c.com',
                            'recipient': 'c3@e.com',
                            'subject': 'Pass',
                            'body': 'Hi',
                            'requested_by': hr2_id,
                            'status': 'FAILED',
                            'rfc_message_id': uuid4().hex,
                            'sent_at': None,
                        },
                    ]
                )
            )

            await db.execute(
                insert(OfferModel).values(
                    id=uuid4(),
                    cv_id=cv1,
                    candidate_id=c1,
                    recruitment_session_id=s1_id,
                    status='ACCEPTED',
                    created_at=dec_ts_aware,
                    updated_at=dec_ts_aware,
                )
            )

        conn = SimpleNamespace(async_sessionmaker=factory)
        all_report = await hr_kpi_report(conn, month='2026-12')
        assert all_report['summary']['activity'] == {
            'cv_screened': 3,
            'candidates_contacted': 1,
            'interviews_scheduled': 2,
            'interviews_evaluated': 2,
        }
        assert all_report['summary']['outcome'] == {
            'interview_passed': 1,
            'offers_sent': 1,
            'offers_accepted': 1,
            'hired': 1,
        }
        assert all_report['summary']['rates'] == {
            'interview_pass_rate': 50.0,
            'offer_accept_rate': 100.0,
        }
        assert len(all_report['by_hr']) == 2

        hr2_report = await hr_kpi_report(conn, month='2026-12', hr_id=hr2_id)
        assert hr2_report['summary']['activity'] == {
            'cv_screened': 1,
            'candidates_contacted': 0,
            'interviews_scheduled': 0,
            'interviews_evaluated': 0,
        }
        assert hr2_report['summary']['outcome'] == {
            'interview_passed': 0,
            'offers_sent': 0,
            'offers_accepted': 0,
            'hired': 0,
        }
        assert len(hr2_report['by_hr']) == 1
        assert hr2_report['by_hr'][0]['hr_id'] == str(hr2_id)
    finally:
        await engine.dispose()


def test_kpi_report_route_auth_and_validation():
    class FakeDb:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

    conn = SimpleNamespace(async_sessionmaker=lambda: FakeDb())
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: conn, provides=DBConnection)
    app = create_app(
        container=make_async_container(provider, FastapiProvider()), routers=[router]
    )
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=uuid4(), role=Role.HR
    )
    with TestClient(app) as client:
        assert (
            client.get('/api/v1/dashboard/hr-manager/kpi-report').status_code
            == 403
        )
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
            id=uuid4(), role=Role.HR_MANAGER
        )
        assert (
            client.get(
                '/api/v1/dashboard/hr-manager/kpi-report?month=bad'
            ).status_code
            == 422
        )
