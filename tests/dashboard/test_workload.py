from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import insert
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from modules.cv.domain.enums import CvFileType, CvProcessingStatus, CvStatus
from modules.cv.infrastructure.persistence.models.tables.candidate import CandidateModel
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.cv.infrastructure.persistence.models.tables.cv_file import CvFileModel
from modules.dashboard.api import require_hr_manager
from modules.dashboard.workload import workload_counts
from modules.email_cv.models import CandidateEmail, GmailCvImport
from modules.offers.models import OfferModel
from modules.recruitment_sessions.models import (
    JobDescriptionModel,
    RecruitmentSessionModel,
)
from modules.users.domain.enums import Gender, Role
from modules.users.infrastructure.persistence.models.orm import UserModel


@pytest.mark.asyncio
@pytest.mark.parametrize(
    'role', [Role.ADMIN, Role.HR, Role.HIRING_MANAGER, Role.TECHNICAL_INTERVIEWER]
)
async def test_dashboard_rejects_other_roles(role):
    with pytest.raises(HTTPException) as error:
        await require_hr_manager(SimpleNamespace(role=role))
    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_workload_counts_real_sql_without_double_counting(tmp_path):
    engine = create_async_engine(
        'sqlite+aiosqlite:///' + (tmp_path / 'dashboard.db').as_posix()
    )
    tables = [
        model.__table__
        for model in (
            UserModel,
            JobDescriptionModel,
            RecruitmentSessionModel,
            CandidateModel,
            CvModel,
            CvFileModel,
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
        now = datetime.now(UTC)
        hr_id, jd_id, session_id = uuid4(), uuid4(), uuid4()
        async with factory() as db, db.begin():
            await db.execute(
                insert(UserModel).values(
                    id=hr_id,
                    username='hr',
                    fullname='HR',
                    email='hr@example.com',
                    password=uuid4().hex,
                    gender=Gender.MALE,
                    role=Role.HR,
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
                    status='COMPLETED',
                    created_by=hr_id,
                )
            )
            await db.execute(
                insert(RecruitmentSessionModel).values(
                    id=session_id,
                    jd_id=jd_id,
                    hiring_manager_id=hr_id,
                    assigned_hr_id=hr_id,
                    headcount=1,
                    status='OPEN',
                    sla_due_at=now + timedelta(days=1),
                )
            )
            for status, deleted in (
                (CvStatus.DRAFT, False),
                (CvStatus.DRAFT, False),
                (CvStatus.INTERVIEW_PASSED, False),
                (CvStatus.INTERVIEW_PASSED, True),
                (CvStatus.HIRED, False),
            ):
                candidate_id, cv_id = uuid4(), uuid4()
                await db.execute(
                    insert(CandidateModel).values(
                        id=candidate_id,
                        full_name='Candidate',
                        deleted_at=now if deleted else None,
                    )
                )
                await db.execute(
                    insert(CvModel).values(
                        id=cv_id,
                        candidate_id=candidate_id,
                        recruitment_session_id=session_id,
                        title='CV',
                        status=status,
                    )
                )
                if status == CvStatus.DRAFT:
                    # Several files/imports still count as only one session.
                    for _ in range(2):
                        file_id = uuid4()
                        await db.execute(
                            insert(CvFileModel).values(
                                id=file_id,
                                cv_id=cv_id,
                                file_name='CV.pdf',
                                file_path='local',
                                file_type=CvFileType.PDF,
                                file_size=100,
                                processing_status=CvProcessingStatus.FAILED,
                            )
                        )
                        await db.execute(
                            insert(GmailCvImport).values(
                                id=uuid4().hex,
                                mailbox='local',
                                message_id=uuid4().hex,
                                part_id='1',
                                sender='local',
                                subject='CV',
                                filename='CV.pdf',
                                s3_key='local',
                                cv_id=cv_id,
                                cv_file_id=file_id,
                                recruitment_session_id=session_id,
                                intake_status='ACCEPTED',
                                screening_result='PENDING',
                                imported_at=now,
                            )
                        )
        conn = SimpleNamespace(async_sessionmaker=factory)
        tasks = {row['kind']: row for row in await workload_counts(conn, now)}
        assert tasks['CV_QUEUE_ATTENTION']['count'] == 1
        assert tasks['CV_QUEUE_ATTENTION']['priority'] == 2
        assert tasks['SESSION_DEADLINE']['count'] == 1
        assert tasks['SESSION_DEADLINE']['priority'] == 1
        assert tasks['OFFER_ATTENTION']['count'] == 1
        assert tasks['JD_PENDING_APPROVAL']['count'] == 1
        assert 'HR_ASSIGNMENT_REQUIRED' not in tasks
        assert set(tasks['OFFER_ATTENTION']) == {
            'kind',
            'label',
            'count',
            'priority',
            'destination',
        }
        assert tasks['OFFER_ATTENTION']['destination'] == 'offers'
        async with factory() as db, db.begin():
            from sqlalchemy import update

            await db.execute(update(RecruitmentSessionModel).values(status='CLOSED'))
        assert [row['kind'] for row in await workload_counts(conn, now)] == [
            'JD_PENDING_APPROVAL'
        ]
    finally:
        await engine.dispose()
