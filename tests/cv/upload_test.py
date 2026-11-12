"""Tests for POST /api/v1/cvs/upload endpoint.

Coverage:
  - 201: upload thành công → tạo candidate, cv, cv_file, ghi disk
  - 413: file quá lớn
  - 415: định dạng không hỗ trợ
  - 400: filename trống
  - Kiểm tra side-effects: 3 bản ghi được tạo đúng trong mock repos
  - Kiểm tra file được ghi ra disk
"""

from __future__ import annotations

import io
import uuid
from collections.abc import Generator
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest
from dishka import AsyncContainer, Provider, Scope, make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.testclient import TestClient

from core.app import create_app, register_middlewares
from modules.ai.extract.application.extract_cv import ExtractCVHandler
from modules.ai.extract.domain.cv_profile import CVProfile
from modules.ai.extract.domain.interfaces import ProfileExtractorABC, TextParserABC
from modules.ai.extract.domain.parsed_cv import ParsedCV
from modules.cv.application.use_cases.upload_and_extract_cv import (
    UploadAndExtractCvHandler,
)
from modules.cv.application.use_cases.upload_cv_file import UploadCvFileHandler
from modules.cv.application.use_cases.upsert_cv_detail import UpsertCvDetailHandler
from modules.cv.domain.constants import (
    ALLOWED_CV_EXTENSIONS,
    MAX_CV_FILE_SIZE_BYTES,
    MAX_CV_FILE_SIZE_MB,
)
from modules.cv.domain.enums import CvProcessingStatus, CvStatus
from modules.cv.domain.interfaces.candidate_repository import CandidateRepositoryABC
from modules.cv.domain.interfaces.cv_file_repository import CvFileRepositoryABC
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.cv.infrastructure.persistence.repositories.mock import (
    MockCandidateRepository,
    MockCertificateRepository,
    MockCvFileRepository,
    MockCvLanguageRepository,
    MockCvRepository,
    MockCvSkillRepository,
    MockEducationRepository,
    MockLanguageRepository,
    MockProjectRepository,
    MockSkillRepository,
    MockWorkExperienceRepository,
)
from modules.cv.presentation.api import cv_upload_router
from modules.cv.presentation.endpoints import CV_PREFIX, CV_UPLOAD

# ── Constants ──────────────────────────────────────────────────────────────────

UPLOAD_URL = f'/api/v1{CV_PREFIX}{CV_UPLOAD}'

SMALL_PDF = b'%PDF-1.4 fake content'
SMALL_DOCX = b'PK\x03\x04 fake docx content'


# ── Fixtures ───────────────────────────────────────────────────────────────────


@pytest.fixture(scope='module')
def mock_candidate_repo() -> MockCandidateRepository:
    return MockCandidateRepository()


@pytest.fixture(scope='module')
def mock_cv_repo() -> MockCvRepository:
    return MockCvRepository()


@pytest.fixture(scope='module')
def mock_cv_file_repo() -> MockCvFileRepository:
    return MockCvFileRepository()


@pytest.fixture(scope='module')
def container(
    mock_candidate_repo: MockCandidateRepository,
    mock_cv_repo: MockCvRepository,
    mock_cv_file_repo: MockCvFileRepository,
) -> AsyncContainer:
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: mock_candidate_repo, provides=CandidateRepositoryABC)
    provider.provide(lambda: mock_cv_repo, provides=CvRepositoryABC)
    provider.provide(lambda: mock_cv_file_repo, provides=CvFileRepositoryABC)

    # File-format-independent tests isolate HTTP validation from parser behavior.
    parser = Mock(spec=TextParserABC)
    parser.parse.return_value = 'Readable CV text'
    parser.parse_document.return_value = ParsedCV('Readable CV text')
    extractor = Mock(spec=ProfileExtractorABC)
    extractor.extract.side_effect = lambda _text: CVProfile()
    extract_handler = ExtractCVHandler(parser, extractor)
    detail_handler = UpsertCvDetailHandler(
        mock_candidate_repo,
        mock_cv_repo,
        MockWorkExperienceRepository(),
        MockEducationRepository(),
        MockProjectRepository(),
        MockCertificateRepository(),
        MockSkillRepository(),
        MockCvSkillRepository(),
        MockLanguageRepository(),
        MockCvLanguageRepository(),
    )
    upload_handler = UploadAndExtractCvHandler(
        UploadCvFileHandler(mock_candidate_repo, mock_cv_repo, mock_cv_file_repo),
        extract_handler,
        detail_handler,
        mock_cv_repo,
        mock_cv_file_repo,
        mock_candidate_repo,
        MagicMock(),
    )
    provider.provide(lambda: upload_handler, provides=UploadAndExtractCvHandler)

    return make_async_container(provider, FastapiProvider())


@pytest.fixture(scope='module')
def client(
    container: AsyncContainer,
    tmp_path_factory,
) -> Generator[TestClient]:
    app = create_app(container=container, routers=[cv_upload_router])
    register_middlewares(app, include_rate_limit=False)

    # Override upload_dir để ghi vào tmp directory trong test
    from core.config import settings

    settings.upload.upload_dir = str(tmp_path_factory.mktemp('uploads'))

    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def clear_repos(
    mock_candidate_repo: MockCandidateRepository,
    mock_cv_repo: MockCvRepository,
    mock_cv_file_repo: MockCvFileRepository,
) -> Generator[None]:
    """Xóa dữ liệu mock trước mỗi test."""
    mock_candidate_repo.clear()
    mock_cv_repo.clear()
    mock_cv_file_repo.clear()
    return


# ── Helper ─────────────────────────────────────────────────────────────────────


def _upload(
    client: TestClient,
    filename: str = 'my_cv.pdf',
    content: bytes = SMALL_PDF,
    content_type: str = 'application/pdf',
) -> dict:

    return client.post(
        UPLOAD_URL,
        files={'file': (filename, io.BytesIO(content), content_type)},
    )


# ── Success tests ──────────────────────────────────────────────────────────────


def test_upload_pdf_returns_201(client: TestClient) -> None:
    response = _upload(client, filename='resume.pdf')
    assert response.status_code == 201


def test_upload_response_structure(client: TestClient) -> None:
    response = _upload(client, filename='resume.pdf')
    body = response.json()

    assert body['success'] is True
    data = body['data']
    assert 'candidate_id' in data
    assert 'cv_id' in data
    assert 'cv_file' in data


def test_upload_cv_file_fields(client: TestClient) -> None:
    response = _upload(client, filename='nguyen_van_a.pdf')
    cv_file = response.json()['data']['cv_file']

    assert cv_file['file_name'] == 'nguyen_van_a.pdf'
    assert cv_file['file_type'] == 'pdf'
    assert cv_file['file_size'] == len(SMALL_PDF)
    assert cv_file['processing_status'] == CvProcessingStatus.COMPLETED.value
    assert cv_file['is_primary'] is True


def test_upload_docx_succeeds(client: TestClient) -> None:
    response = _upload(
        client,
        filename='cv.docx',
        content=SMALL_DOCX,
        content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    )
    assert response.status_code == 201
    assert response.json()['data']['cv_file']['file_type'] == 'docx'


def test_upload_doc_is_not_supported(client: TestClient) -> None:
    response = _upload(
        client,
        filename='cv.doc',
        content=b'fake doc',
        content_type='application/msword',
    )
    assert response.status_code == 415


# ── DB side-effect tests ───────────────────────────────────────────────────────


def test_upload_creates_candidate_record(
    client: TestClient,
    mock_candidate_repo: MockCandidateRepository,
) -> None:
    _upload(client, filename='john_doe.pdf')
    candidates = mock_candidate_repo.all_raw()

    assert len(candidates) == 1
    # full_name dùng tên file làm placeholder
    assert candidates[0].full_name == 'john_doe'


def test_upload_creates_cv_record(
    client: TestClient,
    mock_cv_repo: MockCvRepository,
) -> None:
    _upload(client, filename='my_resume.pdf')
    cvs = mock_cv_repo.all_raw()

    assert len(cvs) == 1
    assert cvs[0].title == 'my_resume'
    assert cvs[0].status == CvStatus.DRAFT.value
    assert cvs[0].processing_status == CvProcessingStatus.COMPLETED.value


def test_upload_creates_cv_file_record(
    client: TestClient,
    mock_cv_file_repo: MockCvFileRepository,
) -> None:
    _upload(client, filename='cv.pdf')
    files = mock_cv_file_repo.all_raw()

    assert len(files) == 1
    assert files[0].file_name == 'cv.pdf'
    assert files[0].is_primary is True


def test_upload_links_cv_to_candidate(
    client: TestClient,
    mock_cv_repo: MockCvRepository,
) -> None:
    response = _upload(client, filename='test.pdf')
    data = response.json()['data']

    candidate_id = uuid.UUID(data['candidate_id'])
    cv_id = uuid.UUID(data['cv_id'])

    cvs = mock_cv_repo.all_raw()
    assert len(cvs) == 1
    assert cvs[0].id == cv_id
    assert cvs[0].candidate_id == candidate_id


def test_upload_cv_file_linked_to_cv(
    client: TestClient,
    mock_cv_file_repo: MockCvFileRepository,
) -> None:
    response = _upload(client, filename='linked.pdf')
    data = response.json()['data']

    cv_id = uuid.UUID(data['cv_id'])
    files = mock_cv_file_repo.all_raw()

    assert len(files) == 1
    assert files[0].cv_id == cv_id


# ── Disk write tests ───────────────────────────────────────────────────────────


def test_upload_writes_file_to_disk(
    client: TestClient,
    mock_cv_file_repo: MockCvFileRepository,
) -> None:
    _upload(client, filename='disk_test.pdf', content=SMALL_PDF)
    files = mock_cv_file_repo.all_raw()

    file_path = Path(files[0].file_path)
    assert file_path.exists()
    assert file_path.read_bytes() == SMALL_PDF


def test_upload_file_path_structure(
    client: TestClient,
    mock_cv_file_repo: MockCvFileRepository,
    mock_cv_repo: MockCvRepository,
) -> None:
    """File path phải có cấu trúc <upload_dir>/<cv_id>/<file_id>.ext."""
    _upload(client, filename='structure.pdf')
    files = mock_cv_file_repo.all_raw()
    cvs = mock_cv_repo.all_raw()

    file_path = Path(files[0].file_path)
    cv_id = str(cvs[0].id)

    assert file_path.suffix == '.pdf'
    assert file_path.parent.name == cv_id


def test_upload_file_name_is_uuid(
    client: TestClient,
    mock_cv_file_repo: MockCvFileRepository,
) -> None:
    """Tên file trên disk phải là UUID (không phải tên gốc)."""
    _upload(client, filename='original_name.pdf')
    files = mock_cv_file_repo.all_raw()

    stem = Path(files[0].file_path).stem
    # Kiểm tra stem là valid UUID
    uuid.UUID(stem)  # raise nếu không phải UUID


# ── Validation error tests ─────────────────────────────────────────────────────


def test_upload_too_large_returns_413(client: TestClient) -> None:
    oversized = b'x' * (MAX_CV_FILE_SIZE_BYTES + 1)
    response = _upload(client, filename='big.pdf', content=oversized)

    assert response.status_code == 413
    assert str(MAX_CV_FILE_SIZE_MB) in response.json()['detail']


def test_upload_unsupported_type_returns_415(client: TestClient) -> None:
    response = _upload(
        client,
        filename='spreadsheet.xlsx',
        content=b'fake xlsx',
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    assert response.status_code == 415
    assert '.xlsx' in response.json()['detail']


def test_upload_txt_extension_returns_415(client: TestClient) -> None:
    """Txt không nằm trong ALLOWED_CV_EXTENSIONS."""
    assert '.txt' not in ALLOWED_CV_EXTENSIONS

    response = _upload(
        client,
        filename='notes.txt',
        content=b'plain text',
        content_type='text/plain',
    )
    assert response.status_code == 415


def test_upload_unsupported_type_does_not_create_records(
    client: TestClient,
    mock_candidate_repo: MockCandidateRepository,
    mock_cv_repo: MockCvRepository,
    mock_cv_file_repo: MockCvFileRepository,
) -> None:
    """Khi validation thất bại — không có bản ghi nào được tạo."""
    _upload(
        client,
        filename='bad.xlsx',
        content=b'fake',
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )

    assert len(mock_candidate_repo.all_raw()) == 0
    assert len(mock_cv_repo.all_raw()) == 0
    assert len(mock_cv_file_repo.all_raw()) == 0


def test_upload_too_large_does_not_create_records(
    client: TestClient,
    mock_candidate_repo: MockCandidateRepository,
    mock_cv_repo: MockCvRepository,
    mock_cv_file_repo: MockCvFileRepository,
) -> None:
    """Khi file quá lớn — không có bản ghi nào được tạo."""
    oversized = b'x' * (MAX_CV_FILE_SIZE_BYTES + 1)
    _upload(client, filename='big.pdf', content=oversized)

    assert len(mock_candidate_repo.all_raw()) == 0
    assert len(mock_cv_repo.all_raw()) == 0
    assert len(mock_cv_file_repo.all_raw()) == 0


# ── Multiple uploads ───────────────────────────────────────────────────────────


def test_multiple_uploads_create_separate_records(
    client: TestClient,
    mock_candidate_repo: MockCandidateRepository,
    mock_cv_repo: MockCvRepository,
    mock_cv_file_repo: MockCvFileRepository,
) -> None:
    """Mỗi upload tạo bộ bản ghi riêng biệt."""
    _upload(client, filename='cv1.pdf')
    _upload(client, filename='cv2.pdf')

    assert len(mock_candidate_repo.all_raw()) == 2
    assert len(mock_cv_repo.all_raw()) == 2
    assert len(mock_cv_file_repo.all_raw()) == 2

    names = {m.full_name for m in mock_candidate_repo.all_raw()}
    assert names == {'cv1', 'cv2'}
