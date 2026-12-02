"""Unit tests cho JD approval workflow — v2 (job_description module).

Kiểm tra HiringManagerJdService và HrManagerJdService với mock DB session.
Các test giữ nguyên coverage logic v1, chuyển sang API v2:
  - approve/reject/request_changes → update_status()
  - UpdateJd (flat skills) → UpdateJdRequest (skills_config)
"""

from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest

from modules.job_description.dtos import UpdateJdRequest
from modules.job_description.dtos.common import SkillsConfigDTO, MustHaveSkillDTO, NiceToHaveSkillDTO
from modules.job_description.dtos.jd_request import UpdateStatusRequest
from modules.job_description.errors import JdDomainError
from modules.job_description.services.hm_service import HiringManagerJdService
from modules.job_description.services.hr_service import HrManagerJdService
from modules.recruitment_sessions.dtos import (
    CreateSessionRequest,
    UpdateSessionRequest,
)
from modules.recruitment_sessions.models import (
    JobDescriptionModel,
    RecruitmentSessionModel,
)
from modules.recruitment_sessions.sessions_service import RecruitmentSessionService
from modules.users.domain.enums import Role
from modules.users.infrastructure.persistence.models.orm import UserModel


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class StubJdExtractor:
    """auto_fill không nằm trong các test này — extractor không được gọi."""

    async def extract(self, description: str):  # pragma: no cover - guard
        raise AssertionError('JD extractor should not be called in these tests.')


@pytest.fixture(autouse=True)
def mock_notification_transport(monkeypatch):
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


def make_jd(status: str, **kwargs) -> JobDescriptionModel:
    defaults = dict(
        id=uuid4(),
        role='Backend Developer',
        level='Middle',
        skills=['Python', 'FastAPI'],
        must_have_skills=[
            {'name': 'Python', 'canonical': 'python', 'min_proficiency': 'working'}
        ],
        nice_to_have_skills=[],
        description='Develop RESTful APIs',
        required_experience='2 years',
        status=status,
        created_by=uuid4(),
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
        domains=[],
        technical_focus=[],
        education={},
        languages=[],
        certifications={},
        scoring_weights={},
        parse_status='PENDING',
        min_experience_months=24,
        max_experience_months=None,
    )
    defaults.update(kwargs)
    return JobDescriptionModel(**defaults)


def make_session_mock(jd: JobDescriptionModel):
    added_events = []
    session_mock = SimpleNamespace(
        execute=AsyncMock(return_value=Mock(scalar_one_or_none=Mock(return_value=jd))),
        add=lambda item: added_events.append(item),
        flush=AsyncMock(),
        refresh=AsyncMock(),
    )
    return session_mock, added_events


# ---------------------------------------------------------------------------
# HM — submit
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_submit_jd_success():
    jd = make_jd('DRAFT')
    session_mock, added_events = make_session_mock(jd)
    service = HiringManagerJdService(make_conn(session_mock), StubJdExtractor())

    result = await service.submit(jd.created_by, jd.id)
    assert result.status == 'PENDING_COMPLETION'
    assert any(e.action == 'SUBMITTED' for e in added_events)


@pytest.mark.asyncio
async def test_submit_jd_idempotent():
    jd = make_jd('PENDING_COMPLETION')
    session_mock, added_events = make_session_mock(jd)
    service = HiringManagerJdService(make_conn(session_mock), StubJdExtractor())

    result = await service.submit(jd.created_by, jd.id)
    assert result.status == 'PENDING_COMPLETION'
    assert len(added_events) == 0  # không thêm event


@pytest.mark.asyncio
async def test_submit_jd_missing_role():
    jd = make_jd('DRAFT', role='')
    session_mock, _ = make_session_mock(jd)
    service = HiringManagerJdService(make_conn(session_mock), StubJdExtractor())

    with pytest.raises(JdDomainError) as exc:
        await service.submit(jd.created_by, jd.id)
    assert exc.value.status == 422
    assert 'role' in exc.value.detail.lower()


@pytest.mark.asyncio
async def test_submit_jd_wrong_status():
    jd = make_jd('APPROVED')
    session_mock, _ = make_session_mock(jd)
    service = HiringManagerJdService(make_conn(session_mock), StubJdExtractor())

    with pytest.raises(JdDomainError) as exc:
        await service.submit(jd.created_by, jd.id)
    assert exc.value.status == 409


# ---------------------------------------------------------------------------
# HM — update (patch)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_update_jd_skills_config():
    jd = make_jd('DRAFT')
    session_mock, _ = make_session_mock(jd)
    service = HiringManagerJdService(make_conn(session_mock), StubJdExtractor())

    dto = UpdateJdRequest(
        skills_config=SkillsConfigDTO(
            must_have_skills=[
                MustHaveSkillDTO(name='Python', canonical='python', min_proficiency='working'),
                MustHaveSkillDTO(name='FastAPI', canonical='fastapi'),
            ],
            nice_to_have_skills=[
                NiceToHaveSkillDTO(name='Redis', canonical='redis'),
            ],
        )
    )
    result = await service.update(jd.created_by, jd.id, dto)
    assert 'Python' in {s.name for s in result.skills_config.must_have_skills}
    assert 'Redis' in {s.name for s in result.skills_config.nice_to_have_skills}


@pytest.mark.asyncio
async def test_update_jd_locked_when_pending():
    jd = make_jd('PENDING_COMPLETION')
    session_mock, _ = make_session_mock(jd)
    service = HiringManagerJdService(make_conn(session_mock), StubJdExtractor())

    with pytest.raises(JdDomainError) as exc:
        await service.update(jd.created_by, jd.id, UpdateJdRequest(role='New Role'))
    assert exc.value.status == 409


# ---------------------------------------------------------------------------
# HR — update_status: approve
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_approve_jd_success():
    jd = make_jd('COMPLETED')
    session_mock, added_events = make_session_mock(jd)
    service = HrManagerJdService(make_conn(session_mock))

    result = await service.update_status(
        uuid4(), jd.id, UpdateStatusRequest(status='APPROVED', reason='Looks great!')
    )
    assert result.status == 'APPROVED'
    assert any(e.action == 'APPROVED' for e in added_events)


@pytest.mark.asyncio
async def test_approve_jd_idempotent():
    jd = make_jd('APPROVED')
    session_mock, added_events = make_session_mock(jd)
    service = HrManagerJdService(make_conn(session_mock))

    result = await service.update_status(
        uuid4(), jd.id, UpdateStatusRequest(status='APPROVED')
    )
    assert result.status == 'APPROVED'
    assert len(added_events) == 0


@pytest.mark.asyncio
async def test_approve_jd_wrong_status():
    jd = make_jd('PENDING_COMPLETION')
    session_mock, _ = make_session_mock(jd)
    service = HrManagerJdService(make_conn(session_mock))

    with pytest.raises(JdDomainError) as exc:
        await service.update_status(
            uuid4(), jd.id, UpdateStatusRequest(status='APPROVED')
        )
    assert exc.value.status == 409


# ---------------------------------------------------------------------------
# HR — update_status: reject
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_reject_jd_success():
    jd = make_jd('COMPLETED')
    session_mock, added_events = make_session_mock(jd)
    service = HrManagerJdService(make_conn(session_mock))

    result = await service.update_status(
        uuid4(), jd.id, UpdateStatusRequest(status='REJECTED', reason='No budget.')
    )
    assert result.status == 'REJECTED'
    assert added_events[0].action == 'REJECTED'


@pytest.mark.asyncio
async def test_reject_jd_missing_reason():
    with pytest.raises(ValueError, match='bắt buộc'):
        UpdateStatusRequest(status='REJECTED', reason='  ')


@pytest.mark.asyncio
async def test_reject_jd_from_pending_completion():
    jd = make_jd('PENDING_COMPLETION')
    session_mock, added_events = make_session_mock(jd)
    service = HrManagerJdService(make_conn(session_mock))

    result = await service.update_status(
        uuid4(), jd.id, UpdateStatusRequest(status='REJECTED', reason='No budget.')
    )
    assert result.status == 'REJECTED'


# ---------------------------------------------------------------------------
# HR — update_status: request_changes
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_request_changes_success():
    jd = make_jd('COMPLETED')
    session_mock, added_events = make_session_mock(jd)
    service = HrManagerJdService(make_conn(session_mock))

    result = await service.update_status(
        uuid4(), jd.id,
        UpdateStatusRequest(status='REQUESTED_CHANGES', reason='Add more skills.')
    )
    assert result.status == 'REQUESTED_CHANGES'
    assert added_events[0].action == 'REQUESTED_CHANGES'


@pytest.mark.asyncio
async def test_request_changes_missing_reason():
    with pytest.raises(ValueError, match='bắt buộc'):
        UpdateStatusRequest(status='REQUESTED_CHANGES')


# ---------------------------------------------------------------------------
# HR — update_status: complete (validate completeness)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_complete_jd_missing_must_have_skills():
    jd = make_jd(
        'PENDING_COMPLETION',
        must_have_skills=[],  # thiếu
        benefits='Good benefits',
        employment_type='FULL_TIME',
        work_mode='REMOTE',
        contact_email='hr@company.com',
        application_instructions='Send CV',
    )
    session_mock, _ = make_session_mock(jd)
    service = HrManagerJdService(make_conn(session_mock))

    with pytest.raises(JdDomainError) as exc:
        await service.update_status(
            uuid4(), jd.id, UpdateStatusRequest(status='COMPLETED')
        )
    assert exc.value.status == 422
    assert 'must_have_skills' in exc.value.detail


@pytest.mark.asyncio
async def test_complete_jd_missing_work_location_for_onsite():
    jd = make_jd(
        'PENDING_COMPLETION',
        benefits='Good benefits',
        employment_type='FULL_TIME',
        work_mode='ONSITE',
        work_location=None,  # bắt buộc với ONSITE
        contact_email='hr@company.com',
        application_instructions='Send CV',
    )
    session_mock, _ = make_session_mock(jd)
    service = HrManagerJdService(make_conn(session_mock))

    with pytest.raises(JdDomainError) as exc:
        await service.update_status(
            uuid4(), jd.id, UpdateStatusRequest(status='COMPLETED')
        )
    assert exc.value.status == 422
    assert 'địa điểm' in exc.value.detail


# ---------------------------------------------------------------------------
# HM + HR — resubmit sau request_changes
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_request_changes_and_resubmit():
    hm_id = uuid4()
    hr_id = uuid4()
    jd = make_jd('COMPLETED', created_by=hm_id)
    added_events = []

    session_mock = SimpleNamespace(
        execute=AsyncMock(return_value=Mock(scalar_one_or_none=Mock(return_value=jd))),
        add=lambda item: added_events.append(item),
        flush=AsyncMock(),
        refresh=AsyncMock(),
    )
    session_mock.begin = lambda: AsyncContextManagerMock(session_mock)
    session_mock.bind = SimpleNamespace(dialect=SimpleNamespace(name='postgresql'))
    conn = SimpleNamespace(async_sessionmaker=lambda: AsyncContextManagerMock(session_mock))

    hr_service = HrManagerJdService(conn)
    hm_service = HiringManagerJdService(conn, StubJdExtractor())

    # HR yêu cầu chỉnh sửa
    changed = await hr_service.update_status(
        hr_id, jd.id,
        UpdateStatusRequest(status='REQUESTED_CHANGES', reason='Add Terraform.')
    )
    assert changed.status == 'REQUESTED_CHANGES'

    # HM cập nhật skills
    updated = await hm_service.update(
        hm_id, jd.id,
        UpdateJdRequest(
            skills_config=SkillsConfigDTO(
                must_have_skills=[
                    MustHaveSkillDTO(name='Kubernetes', canonical='kubernetes'),
                    MustHaveSkillDTO(name='Terraform', canonical='terraform'),
                ],
                nice_to_have_skills=[],
            )
        )
    )
    assert 'Terraform' in {s.name for s in updated.skills_config.must_have_skills}

    # HM gửi lại
    resubmitted = await hm_service.submit(hm_id, jd.id)
    assert resubmitted.status == 'PENDING_COMPLETION'


# ---------------------------------------------------------------------------
# Session lifecycle — giữ nguyên từ v1 (không ảnh hưởng schema JD)
# ---------------------------------------------------------------------------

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
    hm_user = UserModel(id=hm_id, fullname='HM User', role='HIRING_MANAGER', is_active=True)
    hr_user = UserModel(id=hr_id, fullname='HR User', role='HR', is_active=True)

    added_sessions = []
    session_mock = SimpleNamespace(
        execute=AsyncMock(side_effect=[
            Mock(scalar_one_or_none=Mock(return_value=jd)),
            Mock(scalar_one=Mock(return_value=False)),
            Mock(scalar_one=Mock(return_value=False)),
        ]),
        get=AsyncMock(side_effect=[hm_user, hr_user]),
        add=lambda item: added_sessions.append(item),
        flush=AsyncMock(),
        refresh=AsyncMock(),
    )
    session_mock.begin = lambda: AsyncContextManagerMock(session_mock)
    session_mock.bind = SimpleNamespace(dialect=SimpleNamespace(name='postgresql'))
    conn = SimpleNamespace(async_sessionmaker=lambda: AsyncContextManagerMock(session_mock))

    service = RecruitmentSessionService(conn)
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
    session_mock.begin = lambda: AsyncContextManagerMock(session_mock)
    session_mock.bind = SimpleNamespace(dialect=SimpleNamespace(name='postgresql'))
    conn = SimpleNamespace(async_sessionmaker=lambda: AsyncContextManagerMock(session_mock))

    service = RecruitmentSessionService(conn)

    await service.listing(hr_actor, 1, 20, None, None, None, None, '')
    assert hr_actor.id in executed_queries[0].compile().params.values()
    assert 'assigned_hr_id' in str(executed_queries[0])

    executed_queries.clear()
    await service.listing(hm_actor, 1, 20, None, None, None, None, '')
    assert hm_actor.id in executed_queries[0].compile().params.values()

    executed_queries.clear()
    await service.listing(hrm_actor, 1, 20, None, None, None, None, '')
    hrm_params = executed_queries[0].compile().params.values()
    assert hr_actor.id not in hrm_params
    assert hm_actor.id not in hrm_params
