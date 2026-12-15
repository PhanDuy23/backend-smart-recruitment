from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from dishka import Provider, Scope, make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.testclient import TestClient

from core.app import create_app, register_middlewares
from modules.auth.presentation.dependencies import require_interview_participant
from modules.cv.application.use_cases.download_cv_file import DownloadCvFileHandler
from modules.cv.domain.entities.candidate import Candidate
from modules.cv.domain.entities.cv import Cv
from modules.cv.domain.entities.cv_file import CvFile
from modules.cv.domain.enums import CvFileType
from modules.cv.domain.interfaces.cv_file_repository import CvFileRepositoryABC
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.cv.infrastructure.persistence.repositories.mock import (
    MockCandidateRepository,
    MockCvFileRepository,
    MockCvRepository,
)
from modules.cv.presentation.api.cv_download import router as cv_download_router
from modules.cv.presentation.endpoints import CV_PREFIX
from modules.email_cv.google_client import GmailOAuthError
from modules.email_cv.storage import S3CvStorage
from modules.users.domain.enums import Role


class _FakeStorage(S3CvStorage):
    def __init__(self) -> None:
        super().__init__(SimpleNamespace(bucket='b', region='r', prefix='p'))

    async def read(self, key: str) -> bytes:  # noqa: ARG002
        return b'%PDF-fake'


class _MissingObjectStorage(S3CvStorage):
    def __init__(self) -> None:
        super().__init__(SimpleNamespace(bucket='b', region='r', prefix='p'))

    async def read(self, key: str) -> bytes:  # noqa: ARG002
        raise GmailOAuthError(
            'File CV không tồn tại trên kho lưu trữ (đã xóa hoặc chưa được tải lên).',
            404,
        )


@pytest.fixture
def cv_repo() -> MockCvRepository:
    return MockCvRepository()


@pytest.fixture
def file_repo() -> MockCvFileRepository:
    return MockCvFileRepository()


@pytest.fixture
def storage() -> _FakeStorage:
    return _FakeStorage()


async def _seed_cv_with_file(
    cv_repo: MockCvRepository,
    file_repo: MockCvFileRepository,
) -> tuple[Cv, CvFile]:
    candidate = (
        Candidate.Builder().with_full_name('A').with_email('a@ex.com').build()
    )
    await MockCandidateRepository().create(candidate)
    cv = (
        Cv.Builder()
        .with_candidate_id(candidate.id)
        .with_recruitment_session_id(uuid.uuid4())
        .with_title('Dev')
        .build()
    )
    cv = await cv_repo.create(cv)
    cv_file = (
        CvFile.Builder()
        .with_cv_id(cv.id)
        .with_file_name('resume.pdf')
        .with_file_path('s3://b/cv/manual/resume.pdf')
        .with_file_type(CvFileType.PDF)
        .with_file_size(12)
        .with_is_primary(True)
        .build()
    )
    cv_file = await file_repo.create(cv_file)
    return cv, cv_file


@pytest.mark.asyncio
async def test_download_handler(
    cv_repo: MockCvRepository,
    file_repo: MockCvFileRepository,
    storage: _FakeStorage,
) -> None:
    cv, _ = await _seed_cv_with_file(cv_repo, file_repo)
    handler = DownloadCvFileHandler(cv_repo, file_repo, storage)
    result = await handler.handle(cv.id)
    assert result
    payload = result.unwrap_value()
    assert payload.content == b'%PDF-fake'
    assert payload.file_name == 'resume.pdf'
    assert payload.media_type == 'application/pdf'


@pytest.fixture
def client(
    cv_repo: MockCvRepository,
    file_repo: MockCvFileRepository,
    storage: _FakeStorage,
) -> TestClient:
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: cv_repo, provides=CvRepositoryABC)
    provider.provide(lambda: file_repo, provides=CvFileRepositoryABC)
    provider.provide(lambda: storage, provides=S3CvStorage)
    provider.provide(
        lambda: DownloadCvFileHandler(cv_repo, file_repo, storage),
        provides=DownloadCvFileHandler,
    )
    container = make_async_container(provider, FastapiProvider())
    app = create_app(container=container, routers=[cv_download_router])
    register_middlewares(app, include_rate_limit=False)
    app.dependency_overrides[require_interview_participant] = lambda: SimpleNamespace(
        id=uuid.uuid4(),
        role=Role.HR,
    )
    return TestClient(app)


@pytest.mark.asyncio
async def test_api_get_cv_file(
    cv_repo: MockCvRepository,
    file_repo: MockCvFileRepository,
    client: TestClient,
) -> None:
    cv, _ = await _seed_cv_with_file(cv_repo, file_repo)
    response = client.get(f'/api/v1{CV_PREFIX}/{cv.id}/file')
    assert response.status_code == 200
    assert response.content == b'%PDF-fake'
    assert response.headers['content-type'].startswith('application/pdf')


@pytest.mark.asyncio
async def test_api_get_cv_file_missing_on_s3_returns_404(
    cv_repo: MockCvRepository,
    file_repo: MockCvFileRepository,
) -> None:
    missing_storage = _MissingObjectStorage()
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: cv_repo, provides=CvRepositoryABC)
    provider.provide(lambda: file_repo, provides=CvFileRepositoryABC)
    provider.provide(lambda: missing_storage, provides=S3CvStorage)
    provider.provide(
        lambda: DownloadCvFileHandler(cv_repo, file_repo, missing_storage),
        provides=DownloadCvFileHandler,
    )
    container = make_async_container(provider, FastapiProvider())
    app = create_app(container=container, routers=[cv_download_router])
    register_middlewares(app, include_rate_limit=False)
    app.dependency_overrides[require_interview_participant] = lambda: SimpleNamespace(
        id=uuid.uuid4(),
        role=Role.HR,
    )
    client = TestClient(app)
    cv, _ = await _seed_cv_with_file(cv_repo, file_repo)
    response = client.get(f'/api/v1{CV_PREFIX}/{cv.id}/file')
    assert response.status_code == 404
    body = response.json()
    assert body['code'] == 'NOT_FOUND'
    assert 'không tồn tại' in body['detail']