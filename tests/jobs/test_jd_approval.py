from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4
import pytest

from modules.jobs.dtos import (
    CreateSessionRequest,
    UpdateJd,
    UpdateSessionRequest,
)
from modules.jobs.hr_manager_service import HrManagerJdService
from modules.jobs.models import (
    JobDescriptionModel,
    RecruitmentSessionModel,
)
from modules.jobs.service import JdError, JdService
from modules.jobs.sessions_service import RecruitmentSessionService
from modules.users.domain.enums import Role
from modules.users.infrastructure.persistence.models.orm import UserModel


@pytest.fixture(autouse=True)
def mock_notification_transport(monkeypatch):
    """Keep existing fake-session lifecycle tests independent of notification SQL."""
    from modules.notifications.events import publisher

    monkeypatch.setattr(publisher, 'publish', AsyncMock(return_value=1))


class AsyncContextManagerMock:
    def __init__(self, value=None):
        self.value = value

    async def __aenter__(self):
        return self.value

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass


def make_conn(session_mock):
    session_mock.begin = lambda: AsyncContextManagerMock(session_mock)
    session_mock.bind = SimpleNamespace(dialect=SimpleNamespace(name='postgresql'))
    return SimpleNamespace(
        async_sessionmaker=lambda: AsyncContextManagerMock(session_mock)
    )


@pytest.mark.asyncio
async def test_approve_jd_lifecycle():
    actor_id = uuid4()
    jd_id = uuid4()
    jd = JobDescriptionModel(
        id=jd_id,
        role='Backend Lead',
        level='Senior',
        skills=['Python', 'PostgreSQL'],
        description='Lead backend team',
        required_experience='5 years',
        status='COMPLETED',
        created_by=uuid4(),
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    added_events = []
    session_mock = SimpleNamespace(
        execute=AsyncMock(return_value=Mock(scalar_one_or_none=Mock(return_value=jd))),
        add=lambda item: added_events.append(item),
        flush=AsyncMock(),
        refresh=AsyncMock(),
    )
    service = HrManagerJdService(make_conn(session_mock))

    approved = await service.approve(actor_id, jd_id, reason='Looks great!')
    assert approved.status == 'APPROVED'
    assert len(added_events) == 1
    assert added_events[0].action == 'APPROVED'

    # Idempotent call
    re_approved = await service.approve(actor_id, jd_id)
    assert re_approved.status == 'APPROVED'
    assert len(added_events) == 1


@pytest.mark.asyncio
async def test_approve_jd_conflict():
    actor_id = uuid4()
    jd_id = uuid4()
    jd = JobDescriptionModel(
        id=jd_id,
        role='Frontend Dev',
        level='Junior',
        skills=['React'],
        description='Develop UI',
        required_experience='1 year',
        status='PENDING_COMPLETION',
        created_by=uuid4(),
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    session_mock = SimpleNamespace(
        execute=AsyncMock(return_value=Mock(scalar_one_or_none=Mock(return_value=jd))),
        flush=AsyncMock(),
        refresh=AsyncMock(),
    )
    service = HrManagerJdService(make_conn(session_mock))

    with pytest.raises(JdError) as exc_info:
        await service.approve(actor_id, jd_id)
    assert exc_info.value.status == 409


@pytest.mark.asyncio
async def test_reject_jd():
    actor_id = uuid4()
    jd_id = uuid4()
    jd = JobDescriptionModel(
        id=jd_id,
        role='QA Engineer',
        level='Middle',
        skills=['Selenium'],
        description='Test applications',
        required_experience='2 years',
        status='COMPLETED',
        created_by=uuid4(),
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    added_events = []
    session_mock = SimpleNamespace(
        execute=AsyncMock(return_value=Mock(scalar_one_or_none=Mock(return_value=jd))),
        add=lambda item: added_events.append(item),
        flush=AsyncMock(),
        refresh=AsyncMock(),
    )
    service = HrManagerJdService(make_conn(session_mock))

    with pytest.raises(JdError) as exc_info:
        await service.reject(actor_id, jd_id, reason='  ')
    assert exc_info.value.status == 422

    rejected = await service.reject(actor=actor_id, identity=jd_id, reason='No budget.')
    assert rejected.status == 'REJECTED'
    assert added_events[0].action == 'REJECTED'


@pytest.mark.asyncio
async def test_request_changes_and_resubmit():
    actor_id = uuid4()
    hm_id = uuid4()
    jd_id = uuid4()
    jd = JobDescriptionModel(
        id=jd_id,
        role='DevOps Specialist',
        level='Senior',
        skills=['Kubernetes'],
        description='Manage infra',
        required_experience='3 years',
        status='COMPLETED',
        created_by=hm_id,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    added_events = []
    session_mock = SimpleNamespace(
        execute=AsyncMock(return_value=Mock(scalar_one_or_none=Mock(return_value=jd))),
        add=lambda item: added_events.append(item),
        flush=AsyncMock(),
        refresh=AsyncMock(),
    )
    hr_service = HrManagerJdService(make_conn(session_mock))
    hm_service = JdService(make_conn(session_mock))

    changed = await hr_service.request_changes(
        actor_id, jd_id, reason='Please add Terraform to skills.'
    )
    assert changed.status == 'REQUESTED_CHANGES'

    updated = await hm_service.update(
        hm_id, jd_id, UpdateJd(skills=['Kubernetes', 'Terraform'])
    )
    assert 'Terraform' in updated.skills

    with patch('modules.jobs.service.embedding_jd', new_callable=AsyncMock):
        resubmitted = await hm_service.submit(hm_id, jd_id)
    assert resubmitted.status == 'PENDING_COMPLETION'


@pytest.mark.asyncio
async def test_session_lifecycle(monkeypatch):
    from core.config import settings

    monkeypatch.setattr(settings.gmail, 'mailbox', 'recruitment@gmail.com')
    jd_id = uuid4()
    hm_id = uuid4()
    hr_id = uuid4()

    jd = JobDescriptionModel(
        id=jd_id,
        role='Frontend Dev',
        level='Junior',
        skills=['React'],
        description='Desc',
        required_experience='Exp',
        status='APPROVED',
        created_by=hm_id,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    hm_user = UserModel(
        id=hm_id, fullname='HM User', role='HIRING_MANAGER', is_active=True
    )
    hr_user = UserModel(id=hr_id, fullname='HR User', role='HR', is_active=True)

    added_sessions = []
    session_mock = SimpleNamespace(
        execute=AsyncMock(
            side_effect=[
                Mock(scalar_one_or_none=Mock(return_value=jd)),
                Mock(scalar_one=Mock(return_value=False)),
                Mock(scalar_one=Mock(return_value=False)),
            ]
        ),
        get=AsyncMock(side_effect=[hm_user, hr_user]),
        add=lambda item: added_sessions.append(item),
        flush=AsyncMock(),
        refresh=AsyncMock(),
    )
    service = RecruitmentSessionService(make_conn(session_mock))

    dto = CreateSessionRequest(
        jd_id=jd_id,
        assigned_hr_id=hr_id,
        headcount=2,
        salary_min=Decimal('10000000'),
        salary_max=Decimal('20000000'),
        currency='VND',
    )
    res = await service.create(dto)
    assert res.status == 'OPEN'
    assert res.intake_code.startswith('cv-')
    assert res.application_email == f'recruitment+{res.intake_code}@gmail.com'
    assert res.headcount == 2
    assert res.assigned_hr_name == 'HR User'
    assert res.hiring_manager_name == 'HM User'


@pytest.mark.asyncio
async def test_session_listing_for_three_roles():
    hr_actor = SimpleNamespace(id=uuid4(), role=Role.HR)
    hm_actor = SimpleNamespace(id=uuid4(), role=Role.HIRING_MANAGER)
    hrm_actor = SimpleNamespace(id=uuid4(), role=Role.HR_MANAGER)

    executed_queries = []

    def record_execute(query):
        executed_queries.append(query)
        return Mock(scalar_one=Mock(return_value=0), all=Mock(return_value=[]))

    session_mock = SimpleNamespace(
        execute=AsyncMock(side_effect=record_execute),
    )
    service = RecruitmentSessionService(make_conn(session_mock))

    # 1. HR: only see assigned sessions
    await service.listing(hr_actor, 1, 20, None, None, None, None, '')
    hr_params = executed_queries[0].compile().params
    assert hr_actor.id in hr_params.values()
    assert 'assigned_hr_id' in str(executed_queries[0])

    # 2. HM: see sessions related to them
    executed_queries.clear()
    await service.listing(hm_actor, 1, 20, None, None, None, None, '')
    hm_params = executed_queries[0].compile().params
    assert hm_actor.id in hm_params.values()
    assert 'hiring_manager_id' in str(executed_queries[0]) or 'created_by' in str(
        executed_queries[0]
    )

    # 3. HR Manager: see all sessions without personal filter
    executed_queries.clear()
    await service.listing(hrm_actor, 1, 20, None, None, None, None, '')
    hrm_params = executed_queries[0].compile().params
    assert hr_actor.id not in hrm_params.values()
    assert hm_actor.id not in hrm_params.values()
