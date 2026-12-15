from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from dishka import Provider, Scope, make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.testclient import TestClient

from core.app import create_app, register_middlewares
from modules.auth.presentation.dependencies import require_interview_participant
from modules.cv.application.use_cases.update_cv_note import UpdateCvNoteHandler
from modules.cv.domain.entities.candidate import Candidate
from modules.cv.domain.entities.cv import Cv
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.cv.infrastructure.persistence.repositories.mock import (
    MockCandidateRepository,
    MockCvRepository,
)
from modules.cv.presentation.api.profile_update import cv_profile_router
from modules.cv.presentation.endpoints import CV_PREFIX
from modules.users.domain.enums import Role


@pytest.fixture
def cv_repo() -> MockCvRepository:
    return MockCvRepository()


@pytest.fixture
def handler(cv_repo: MockCvRepository) -> UpdateCvNoteHandler:
    return UpdateCvNoteHandler(cv_repo)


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
async def test_update_note_and_clear(
    cv_repo: MockCvRepository,
    handler: UpdateCvNoteHandler,
) -> None:
    from modules.cv.presentation.dtos.cv_note import UpdateCvNoteRequestDTO

    cv = await _seed_cv(cv_repo)
    long_text = 'Ghi chú HR.\n' + ('dòng ' * 5000)
    saved = await handler.handle(
        cv.id,
        uuid.uuid4(),
        UpdateCvNoteRequestDTO(note=long_text),
    )
    assert saved
    assert saved.unwrap_value().note == long_text

    cleared = await handler.handle(
        cv.id,
        uuid.uuid4(),
        UpdateCvNoteRequestDTO(note=None),
    )
    assert cleared.unwrap_value().note is None


@pytest.fixture
def client(cv_repo: MockCvRepository) -> TestClient:
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: cv_repo, provides=CvRepositoryABC)
    provider.provide(lambda: UpdateCvNoteHandler(cv_repo), provides=UpdateCvNoteHandler)
    container = make_async_container(provider, FastapiProvider())
    app = create_app(container=container, routers=[cv_profile_router])
    register_middlewares(app, include_rate_limit=False)
    app.dependency_overrides[require_interview_participant] = lambda: SimpleNamespace(
        id=uuid.uuid4(),
        role=Role.HR,
    )
    return TestClient(app)


@pytest.mark.asyncio
async def test_api_patch_note(cv_repo: MockCvRepository, client: TestClient) -> None:
    cv = await _seed_cv(cv_repo)
    response = client.patch(
        f'/api/v1{CV_PREFIX}/{cv.id}/note',
        json={'note': 'Phỏng vấn vòng 2 — ưu tiên cao'},
    )
    assert response.status_code == 200
    body = response.json()['data']
    assert body['note'].startswith('Phỏng vấn')
    assert body['id'] == str(cv.id)
