from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from dishka import Provider, Scope, make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.testclient import TestClient

from core.app import create_app, register_middlewares
from modules.auth.presentation.dependencies import require_session_viewer
from modules.cv.application.use_cases.update_cv_interview_schedule import (
    UpdateCvInterviewScheduleHandler,
)
from modules.cv.domain.entities.candidate import Candidate
from modules.cv.domain.entities.cv import Cv
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.cv.infrastructure.persistence.repositories.mock import (
    MockCandidateRepository,
    MockCvRepository,
)
from modules.cv.presentation.api.profile_update import cv_profile_router
from modules.cv.presentation.dtos.cv_interview_schedule import (
    UpdateCvInterviewScheduleRequestDTO,
)
from modules.cv.presentation.endpoints import CV_PREFIX
from modules.users.domain.enums import Role


@pytest.fixture
def cv_repo() -> MockCvRepository:
    return MockCvRepository()


@pytest.fixture
def handler(cv_repo: MockCvRepository) -> UpdateCvInterviewScheduleHandler:
    return UpdateCvInterviewScheduleHandler(cv_repo)


async def _seed_cv(repo: MockCvRepository) -> Cv:
    candidate = (
        Candidate.Builder().with_full_name('A').with_email('a@ex.com').build()
    )
    await MockCandidateRepository().create(candidate)
    entity = (
        Cv.Builder()
        .with_candidate_id(candidate.id)
        .with_recruitment_session_id(uuid.uuid4())
        .with_title('Dev')
        .build()
    )
    return await repo.create(entity)


@pytest.mark.asyncio
async def test_update_interview_schedule_and_clear(
    cv_repo: MockCvRepository,
    handler: UpdateCvInterviewScheduleHandler,
) -> None:
    cv = await _seed_cv(cv_repo)
    saved = await handler.handle(
        cv.id,
        uuid.uuid4(),
        UpdateCvInterviewScheduleRequestDTO(
            interview_schedule='14/11/2026 14:00 — Google Meet',
            interview_mode='ONLINE',
            interview_location='https://meet.google.com/abc-defg-hij',
        ),
    )
    assert saved
    assert saved.unwrap_value().interview_schedule == '14/11/2026 14:00 — Google Meet'
    assert saved.unwrap_value().interview_mode == 'ONLINE'
    assert (
        saved.unwrap_value().interview_location
        == 'https://meet.google.com/abc-defg-hij'
    )

    cleared = await handler.handle(
        cv.id,
        uuid.uuid4(),
        UpdateCvInterviewScheduleRequestDTO(interview_schedule=None),
    )
    assert cleared.unwrap_value().interview_schedule is None
    assert cleared.unwrap_value().interview_mode is None
    assert cleared.unwrap_value().interview_location is None


@pytest.fixture
def client(cv_repo: MockCvRepository) -> TestClient:
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: cv_repo, provides=CvRepositoryABC)
    provider.provide(
        lambda: UpdateCvInterviewScheduleHandler(cv_repo),
        provides=UpdateCvInterviewScheduleHandler,
    )
    container = make_async_container(provider, FastapiProvider())
    app = create_app(container=container, routers=[cv_profile_router])
    register_middlewares(app, include_rate_limit=False)
    app.dependency_overrides[require_session_viewer] = lambda: SimpleNamespace(
        id=uuid.uuid4(),
        role=Role.HR,
    )
    return TestClient(app)


@pytest.mark.asyncio
async def test_api_patch_interview_schedule(
    cv_repo: MockCvRepository,
    client: TestClient,
) -> None:
    cv = await _seed_cv(cv_repo)
    response = client.patch(
        f'/api/v1{CV_PREFIX}/{cv.id}/interview-schedule',
        json={
            'interview_schedule': 'PV vòng 1: thứ Hai 9h',
            'interview_mode': 'OFFLINE',
            'interview_location': 'Tầng 12, Quận 1',
        },
    )
    assert response.status_code == 200
    body = response.json()['data']
    assert body['interview_schedule'].startswith('PV vòng 1')
    assert body['interview_mode'] == 'OFFLINE'
    assert body['interview_location'] == 'Tầng 12, Quận 1'
    assert body['id'] == str(cv.id)