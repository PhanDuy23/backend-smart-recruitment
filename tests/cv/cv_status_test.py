from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from dishka import Provider, Scope, make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.testclient import TestClient

from core.app import create_app, register_middlewares
from modules.auth.presentation.dependencies import require_session_viewer
from modules.cv.application.use_cases.update_cv_status import UpdateCvStatusHandler
from modules.cv.domain.entities.candidate import Candidate
from modules.cv.domain.entities.cv import Cv
from modules.cv.domain.enums import CvStatus
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.cv.infrastructure.persistence.repositories.mock import (
    MockCandidateRepository,
    MockCvRepository,
)
from modules.cv.presentation.api.profile_update import cv_profile_router
from modules.cv.presentation.dtos.cv_status import UpdateCvStatusRequestDTO
from modules.cv.presentation.endpoints import CV_PREFIX
from modules.users.domain.enums import Role


@pytest.fixture
def cv_repo() -> MockCvRepository:
    return MockCvRepository()


@pytest.fixture
def handler(cv_repo: MockCvRepository) -> UpdateCvStatusHandler:
    return UpdateCvStatusHandler(cv_repo)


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
async def test_update_status(
    cv_repo: MockCvRepository,
    handler: UpdateCvStatusHandler,
) -> None:
    cv = await _seed_cv(cv_repo)
    assert cv.status == CvStatus.DRAFT

    saved = await handler.handle(
        cv.id,
        uuid.uuid4(),
        UpdateCvStatusRequestDTO(status=CvStatus.ACTIVE),
    )
    assert saved
    assert saved.unwrap_value().status == CvStatus.ACTIVE

    archived = await handler.handle(
        cv.id,
        uuid.uuid4(),
        UpdateCvStatusRequestDTO(status=CvStatus.ARCHIVED),
    )
    assert archived.unwrap_value().status == CvStatus.ARCHIVED

    cv_pass = await handler.handle(
        cv.id,
        uuid.uuid4(),
        UpdateCvStatusRequestDTO(status=CvStatus.CV_PASSED),
    )
    assert cv_pass.unwrap_value().status == CvStatus.CV_PASSED

    interview_fail = await handler.handle(
        cv.id,
        uuid.uuid4(),
        UpdateCvStatusRequestDTO(status=CvStatus.INTERVIEW_FAILED),
    )
    assert interview_fail.unwrap_value().status == CvStatus.INTERVIEW_FAILED


@pytest.fixture
def client(cv_repo: MockCvRepository) -> TestClient:
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: cv_repo, provides=CvRepositoryABC)
    provider.provide(
        lambda: UpdateCvStatusHandler(cv_repo),
        provides=UpdateCvStatusHandler,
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
async def test_api_patch_status(cv_repo: MockCvRepository, client: TestClient) -> None:
    cv = await _seed_cv(cv_repo)
    response = client.patch(
        f'/api/v1{CV_PREFIX}/{cv.id}/status',
        json={'status': 'CV_PASSED'},
    )
    assert response.status_code == 200
    body = response.json()['data']
    assert body['status'] == 'CV_PASSED'
    assert body['id'] == str(cv.id)