from datetime import date, time
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlactive import DBConnection

from core.persistence.orm import AppBase
from modules.availability.models import (
    UserAvailabilityScheduleModel,
    UserAvailabilitySlotModel,
)
from modules.availability.service import AvailabilityScheduleService
from modules.recruitment_sessions.models import (
    JobDescriptionModel,
    RecruitmentSessionModel,
)
from modules.users.domain.enums import Gender, Role
from modules.users.infrastructure.persistence.models.orm import UserModel


@pytest.mark.asyncio
async def test_get_by_recruitment_session_includes_personal_interviewer_availability():
    conn = DBConnection('sqlite+aiosqlite:///:memory:')
    async with conn.async_engine.begin() as c:
        await c.run_sync(AppBase.metadata.create_all)

    hr_id = uuid4()
    hm_id = uuid4()
    interviewer_id = uuid4()
    jd_id = uuid4()
    session_id = uuid4()
    personal_sched_id = uuid4()
    archived_sched_id = uuid4()
    hr_sched_id = uuid4()

    async with conn.async_sessionmaker() as db, db.begin():
        db.add_all(
            [
                UserModel(
                    id=hm_id,
                    username='hm1',
                    fullname='Hiring Manager',
                    email='hm@example.com',
                    password='x',
                    gender=Gender.MALE,
                    role=Role.HIRING_MANAGER,
                    is_active=True,
                ),
                UserModel(
                    id=hr_id,
                    username='hr1',
                    fullname='HR Recruiter',
                    email='hr@example.com',
                    password='x',
                    gender=Gender.FEMALE,
                    role=Role.HR,
                    is_active=True,
                ),
                UserModel(
                    id=interviewer_id,
                    username='ti1',
                    fullname='Tech Interviewer',
                    email='ti@example.com',
                    password='x',
                    gender=Gender.MALE,
                    role=Role.TECHNICAL_INTERVIEWER,
                    is_active=True,
                ),
                JobDescriptionModel(
                    id=jd_id,
                    role='Backend Engineer',
                    level='Middle',
                    skills=['Python'],
                    description='Backend',
                    required_experience='2 years',
                    created_by=hm_id,
                    status='APPROVED',
                ),
                RecruitmentSessionModel(
                    id=session_id,
                    jd_id=jd_id,
                    hiring_manager_id=hm_id,
                    assigned_hr_id=hr_id,
                    intake_code='BE-2026',
                    status='OPEN',
                ),
                UserAvailabilityScheduleModel(
                    id=personal_sched_id,
                    user_id=interviewer_id,
                    recruitment_session_id=None,
                    name='Lịch rảnh cá nhân',
                    status='active',
                ),
                UserAvailabilitySlotModel(
                    schedule_id=personal_sched_id,
                    slot_date=date(2026, 12, 15),
                    start_time=time(9, 0),
                    end_time=time(11, 0),
                ),
                UserAvailabilityScheduleModel(
                    id=archived_sched_id,
                    user_id=interviewer_id,
                    recruitment_session_id=None,
                    name='Lịch cũ đã lưu trữ',
                    status='archived',
                ),
                UserAvailabilityScheduleModel(
                    id=hr_sched_id,
                    user_id=hr_id,
                    recruitment_session_id=None,
                    name='Lịch thử nghiệm của HR',
                    status='active',
                ),
            ]
        )

    service = AvailabilityScheduleService(conn)
    res = await service.get_by_recruitment_session(
        actor=SimpleNamespace(id=hr_id, role=Role.HR),
        recruitment_session_id=session_id,
    )

    assert [s.id for s in res.schedules] == [personal_sched_id]
    assert len(res.schedules[0].slots) == 1
    assert res.schedules[0].slots[0].slot_date == date(2026, 12, 15)
