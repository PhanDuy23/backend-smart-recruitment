from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlactive import DBConnection

from core.persistence.orm import AppBase
from modules.recruitment_sessions.sessions_service import RecruitmentSessionService
from modules.users.domain.enums import Gender, Role
from modules.users.infrastructure.persistence.models.orm import UserModel


@pytest.mark.asyncio
async def test_form_options_returns_active_interviewers_alongside_hrs():
    conn = DBConnection('sqlite+aiosqlite:///:memory:')
    async with conn.async_engine.begin() as c:
        await c.run_sync(AppBase.metadata.create_all)

    hr_id = uuid4()
    interviewer_id = uuid4()
    inactive_interviewer_id = uuid4()

    async with conn.async_sessionmaker() as db, db.begin():
        db.add_all(
            [
                UserModel(
                    id=hr_id,
                    username='hr1',
                    fullname='HR Một',
                    email='hr1@example.com',
                    password='x',
                    gender=Gender.FEMALE,
                    role=Role.HR,
                    is_active=True,
                ),
                UserModel(
                    id=interviewer_id,
                    username='ti1',
                    fullname='Tech Lead PV',
                    email='ti1@example.com',
                    password='x',
                    gender=Gender.MALE,
                    role=Role.TECHNICAL_INTERVIEWER,
                    is_active=True,
                ),
                UserModel(
                    id=inactive_interviewer_id,
                    username='ti2',
                    fullname='Inactive PV',
                    email='ti2@example.com',
                    password='x',
                    gender=Gender.MALE,
                    role=Role.TECHNICAL_INTERVIEWER,
                    is_active=False,
                ),
            ]
        )

    service = RecruitmentSessionService(conn)
    result = await service.form_options(actor=SimpleNamespace(id=hr_id, role=Role.HR))

    assert [item['id'] for item in result['hrs']] == [str(hr_id)]
    assert result['interviewers'] == [
        {
            'id': str(interviewer_id),
            'fullname': 'Tech Lead PV',
            'email': 'ti1@example.com',
        }
    ]
