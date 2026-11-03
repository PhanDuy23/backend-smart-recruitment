import json
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import event, select, func
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from modules.email_cv.intake import GmailIntakeService
from modules.email_cv.intake_api import IntakeDecision
from modules.email_cv.models import Base as GmailBase, GmailCvImport, GmailIntakeEvent
from modules.email_cv.google_client import GmailOAuthError
from modules.jobs.models import (
    Base as JobsBase,
    JobDescriptionModel,
    RecruitmentSessionModel,
)
from modules.users.infrastructure.persistence.models.orm import UserModel


@pytest_asyncio.fixture
async def intake():
    engine = create_async_engine('sqlite+aiosqlite:///:memory:')
    event.listen(
        engine.sync_engine,
        'connect',
        lambda conn, _: conn.create_function(
            'jsonb_typeof',
            1,
            lambda s: 'array' if isinstance(json.loads(s), list) else 'object',
        ),
    )
    async with engine.begin() as connection:
        await connection.run_sync(UserModel.metadata.create_all)
        await connection.run_sync(JobsBase.metadata.create_all)
        await connection.run_sync(GmailBase.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    actor_id, jd_id, session_id = uuid4(), uuid4(), uuid4()
    hr_id = uuid4()
    async with factory() as session, session.begin():
        session.add(
            UserModel(
                id=actor_id,
                username='manager',
                fullname='HR Manager',
                email='manager@example.invalid',
                password='not-a-real-password',
                gender='MALE',
                role='HR_MANAGER',
            )
        )
        session.add(
            UserModel(
                id=hr_id,
                username='hr',
                fullname='HR',
                email='hr@example.invalid',
                password='test',
                gender='MALE',
                role='HR',
                is_active=True,
            )
        )
        await session.flush()
        session.add(
            JobDescriptionModel(
                id=jd_id,
                role='Backend',
                level='Middle',
                skills=['Python'],
                description='Example',
                required_experience='2 years',
                status='APPROVED',
                created_by=actor_id,
            )
        )
        await session.flush()
        session.add(
            RecruitmentSessionModel(
                id=session_id,
                jd_id=jd_id,
                hiring_manager_id=actor_id,
                status='OPEN',
                assigned_hr_id=hr_id,
                intake_code='be001',
            )
        )
        await session.flush()
        for identity, name in [('a' * 64, 'CV_100%.pdf'), ('b' * 64, 'Another.pdf')]:
            session.add(
                GmailCvImport(
                    id=identity,
                    mailbox='jobs@example.invalid',
                    message_id=identity,
                    part_id='0',
                    sender='candidate@example.invalid',
                    subject='[BE001] CV',
                    filename=name,
                    s3_key='cv/test',
                    cv_id=uuid4(),
                    cv_file_id=uuid4(),
                    imported_at=datetime.now(UTC),
                    recipient_addresses='[]',
                    intake_status='UNCLASSIFIED',
                    routing_reason='MISSING_CODE',
                )
            )
    service = GmailIntakeService(
        SimpleNamespace(async_sessionmaker=factory),
        SimpleNamespace(read=AsyncMock(return_value=b'%PDF-test')),
    )
    yield service, factory, actor_id, session_id
    await engine.dispose()


@pytest.mark.asyncio
async def test_assignment_transfers_to_hr_and_manager_cannot_review(intake):
    service, factory, actor, session_id = intake
    identity = 'a' * 64
    await service.change(identity, actor, 'assign', 'Correct position', session_id)
    item = await service.detail(identity)
    assert item['position'] == 'Backend'
    assert item['intake_status'] == 'PENDING_REVIEW'
    with pytest.raises(GmailOAuthError) as error:
        await service.change(identity, actor, 'accept', 'CV valid', None)
    assert error.value.status == 409
    with pytest.raises(GmailOAuthError):
        await service.change(identity, actor, 'reject', 'Cannot override HR', None)
    assert (await service.listing(1, 20, None, ''))['total'] == 1
    routed = await service.listing(1, 20, None, '', view='routed')
    assert routed['total'] == 1
    assert routed['items'][0]['intake_status'] == 'PENDING_REVIEW'
    assert len((await service.detail(identity))['history']) == 1


@pytest.mark.asyncio
async def test_literal_search_and_pagination(intake):
    service, *_ = intake
    data = await service.listing(1, 1, None, '%')
    assert data['total'] == 1 and data['items'][0]['filename'] == 'CV_100%.pdf'
    data = await service.listing(2, 1, 'UNCLASSIFIED', '')
    assert data['total'] == 2 and len(data['items']) == 1


@pytest.mark.asyncio
async def test_unclassified_cannot_be_accepted_and_closed_session_cannot_be_assigned(
    intake,
):
    service, factory, actor, session_id = intake
    with pytest.raises(GmailOAuthError):
        await service.change('a' * 64, actor, 'accept', '', None)
    async with factory() as session, session.begin():
        recruitment = await session.get(RecruitmentSessionModel, session_id)
        recruitment.status = 'CLOSED'
    with pytest.raises(GmailOAuthError):
        await service.change('a' * 64, actor, 'assign', '', session_id)
    assert (await service.detail('a' * 64))['history'] == []


@pytest.mark.asyncio
async def test_reject_preserves_reason_and_file_is_loaded_by_import_id(intake):
    service, _, actor, _ = intake
    await service.change('a' * 64, actor, 'reject', 'Missing CV content', None)
    item = await service.detail('a' * 64)
    assert item['intake_status'] == 'INVALID'
    assert item['history'][0]['reason'] == 'Missing CV content'
    assert (await service.file('a' * 64))[0] == b'%PDF-test'
    with pytest.raises(GmailOAuthError) as error:
        await service.file('missing')
    assert error.value.status == 404


def test_reject_requires_nonblank_reason():
    with pytest.raises(ValueError):
        IntakeDecision(action='reject', reason='  ')
    with pytest.raises(ValueError):
        IntakeDecision(action='assign')


@pytest.mark.asyncio
async def test_only_assigned_hr_can_review_once_in_open_session(intake):
    from modules.jobs.sessions_service import RecruitmentSessionService
    from modules.jobs.service import JdError
    from modules.users.domain.enums import Role

    service, factory, manager_id, session_id = intake
    identity = 'a' * 64
    await service.change(identity, manager_id, 'assign', '', session_id)
    sessions = RecruitmentSessionService(SimpleNamespace(async_sessionmaker=factory))
    # Session visibility is covered separately; exercise the write permission here.
    sessions.detail = AsyncMock()
    async with factory() as db:
        recruitment = await db.get(RecruitmentSessionModel, session_id)
        hr_id = recruitment.assigned_hr_id
    for actor in (
        SimpleNamespace(id=manager_id, role=Role.HR_MANAGER),
        SimpleNamespace(id=uuid4(), role=Role.HR),
    ):
        with pytest.raises(JdError) as error:
            await sessions.decide_session_cv(actor, session_id, identity, 'approve')
        assert error.value.status == 403
    hr = SimpleNamespace(id=hr_id, role=Role.HR)
    result = await sessions.decide_session_cv(hr, session_id, identity, 'approve')
    assert result['status'] == 'APPROVED'
    await sessions.decide_session_cv(hr, session_id, identity, 'approve')
    assert len((await service.detail(identity))['history']) == 2
    with pytest.raises(JdError):
        await sessions.decide_session_cv(hr, session_id, identity, 'reject')
    async with factory() as db, db.begin():
        recruitment = await db.get(RecruitmentSessionModel, session_id)
        recruitment.status = 'CLOSED'
    with pytest.raises(JdError) as error:
        await sessions.decide_session_cv(hr, session_id, identity, 'approve')
    assert error.value.status == 409


@pytest.mark.asyncio
async def test_assign_requires_active_hr_and_reject_requires_reason(intake):
    service, factory, manager_id, session_id = intake
    async with factory() as db, db.begin():
        recruitment = await db.get(RecruitmentSessionModel, session_id)
        recruitment.assigned_hr_id = None
    with pytest.raises(GmailOAuthError) as error:
        await service.change('a' * 64, manager_id, 'assign', '', session_id)
    assert error.value.status == 409
    with pytest.raises(GmailOAuthError):
        await service.change('a' * 64, manager_id, 'reject', ' ', None)


@pytest.mark.asyncio
async def test_api_requires_manager_and_validates_review_payload(intake):
    from dishka import Provider, Scope, make_async_container
    from dishka.integrations.fastapi import FastapiProvider, setup_dishka
    from fastapi import FastAPI
    import httpx
    from modules.auth.presentation.dependencies import require_hr_manager
    from modules.email_cv.intake_api import router

    service, _, actor, _ = intake
    provider = Provider(scope=Scope.APP)

    def provide_service() -> GmailIntakeService:
        return service

    provider.provide(provide_service)
    container = make_async_container(provider, FastapiProvider())
    app = FastAPI()
    app.include_router(router, prefix='/api/v1/email-cv')
    setup_dishka(container, app)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url='http://test'
        ) as client:
            denied = await client.get('/api/v1/email-cv/intake')
            assert denied.status_code == 401
            app.dependency_overrides[require_hr_manager] = lambda: SimpleNamespace(
                id=actor
            )
            listing = await client.get('/api/v1/email-cv/intake')
            assert listing.status_code == 200
            assert listing.headers['cache-control'] == 'no-store'
            assert listing.json()['data']['total'] == 2
            invalid = await client.post(
                '/api/v1/email-cv/intake/' + 'a' * 64 + '/decision',
                json={'action': 'reject', 'reason': '  '},
            )
            assert invalid.status_code == 422
            decision = await client.post(
                '/api/v1/email-cv/intake/' + 'a' * 64 + '/decision',
                json={'action': 'reject', 'reason': 'Not a CV'},
            )
            assert decision.status_code == 200
            assert decision.json()['data']['intake_status'] == 'INVALID'
    finally:
        await container.close()
