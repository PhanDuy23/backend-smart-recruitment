from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlactive import DBConnection

from core.persistence.orm import AppBase
from modules.cv.domain.enums import CvStatus
from modules.cv.infrastructure.persistence.models.tables.candidate import (
    CandidateModel,
)
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.email_cv.models import GmailCvImport
from modules.offers.models import OfferModel
from modules.recruitment_sessions.models import (
    JobDescriptionModel,
    RecruitmentSessionModel,
)
from modules.recruitment_sessions.sessions_service import RecruitmentSessionService
from modules.users.infrastructure.persistence.models.orm import UserModel


@pytest.mark.asyncio
async def test_hired_count_ignores_accepted_intake_and_counts_real_hires():
    conn = DBConnection('sqlite+aiosqlite:///:memory:')
    async with conn.async_engine.begin() as c:
        await c.run_sync(AppBase.metadata.create_all)

    hr_id = uuid4()
    hm_id = uuid4()
    jd_id = uuid4()
    session_id = uuid4()

    async with conn.async_sessionmaker() as db, db.begin():
        db.add_all(
            [
                UserModel(
                    id=hm_id,
                    username='hm1',
                    fullname='HM 1',
                    email='hm1@example.com',
                    password='x',
                    gender='MALE',
                    role='HIRING_MANAGER',
                ),
                UserModel(
                    id=hr_id,
                    username='hr1',
                    fullname='HR 1',
                    email='hr1@example.com',
                    password='x',
                    gender='FEMALE',
                    role='HR',
                    is_active=True,
                ),
                JobDescriptionModel(
                    id=jd_id,
                    role='Backend Engineer',
                    level='Middle',
                    skills=['Python'],
                    description='Backend',
                    required_experience='2 years',
                    status='COMPLETED',
                    created_by=hm_id,
                ),
                RecruitmentSessionModel(
                    id=session_id,
                    jd_id=jd_id,
                    hiring_manager_id=hm_id,
                    assigned_hr_id=hr_id,
                    headcount=2,
                    status='OPEN',
                    intake_code='be-01',
                ),
            ]
        )

        # 5 CVs accepted at intake (uploaded/imported), none hired yet
        cv_ids = []
        for i in range(5):
            cand_id = uuid4()
            cv_id = uuid4()
            cv_ids.append((cand_id, cv_id))
            db.add(
                CandidateModel(
                    id=cand_id,
                    full_name=f'Candidate {i}',
                    email=f'c{i}@example.com',
                )
            )
            db.add(
                CvModel(
                    id=cv_id,
                    candidate_id=cand_id,
                    recruitment_session_id=session_id,
                    title=f'CV {i}',
                    status=CvStatus.ACTIVE,
                )
            )
            db.add(
                GmailCvImport(
                    id=f'{i:064d}',
                    mailbox='jobs@example.com',
                    message_id=f'msg-{i}',
                    part_id='0',
                    sender=f'c{i}@example.com',
                    subject='CV',
                    filename=f'cv{i}.pdf',
                    s3_key=f'k/{i}',
                    cv_id=cv_id,
                    cv_file_id=uuid4(),
                    imported_at=datetime.now(UTC),
                    recipient_addresses='[]',
                    recruitment_session_id=session_id,
                    intake_status='ACCEPTED',
                    screening_result='PENDING',
                )
            )

    svc = RecruitmentSessionService(conn)
    async with conn.async_sessionmaker() as db:
        counts = await svc._compute_counts(db, [session_id])
        assert counts[session_id] == {'hired': 0, 'pending': 0, 'total': 5}

    # Only the second CV has an accepted offer. A HIRED flag alone is insufficient.
    async with conn.async_sessionmaker() as db, db.begin():
        cv0 = await db.get(CvModel, cv_ids[0][1])
        assert cv0 is not None
        cv0.status = CvStatus.HIRED

        db.add(
            OfferModel(
                id=uuid4(),
                cv_id=cv_ids[1][1],
                candidate_id=cv_ids[1][0],
                recruitment_session_id=session_id,
                status='ACCEPTED',
            )
        )

        # Deleted HIRED CV must not be counted
        cv2 = await db.get(CvModel, cv_ids[2][1])
        assert cv2 is not None
        cv2.status = CvStatus.HIRED
        cv2.deleted_at = datetime.now(UTC)

    async with conn.async_sessionmaker() as db:
        counts = await svc._compute_counts(db, [session_id])
        assert counts[session_id] == {'hired': 1, 'pending': 0, 'total': 5}

    # Accept offers for both HIRED records. Only the non-deleted CV counts.
    async with conn.async_sessionmaker() as db, db.begin():
        for index in (0, 2):
            candidate_id, cv_id = cv_ids[index]
            db.add(
                OfferModel(
                    id=uuid4(),
                    cv_id=cv_id,
                    candidate_id=candidate_id,
                    recruitment_session_id=session_id,
                    status='ACCEPTED',
                )
            )

    async with conn.async_sessionmaker() as db:
        counts = await svc._compute_counts(db, [session_id])
        assert counts[session_id] == {'hired': 2, 'pending': 0, 'total': 5}

    await conn.close()
