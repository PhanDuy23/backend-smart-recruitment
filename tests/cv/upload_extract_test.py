from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, Mock
from uuid import uuid4

import pytest
from dishka import Provider, Scope, make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.testclient import TestClient
from simple_result import Err

from core.app import create_app
from core.config import settings
from modules.ai.extract.application.extract_cv import ExtractCVHandler
from modules.ai.extract.domain.exceptions import (
    ExtractionConfigError,
    ExtractionOutputError,
    ExtractionTimeoutError,
    ExtractionUnavailableError,
)
from modules.ai.extract.infrastructure.parsers.file_parser import CVFileParser
from modules.cv.application.use_cases.upload_and_extract_cv import (
    UploadAndExtractCvHandler,
)
from modules.cv.application.use_cases.upload_cv_file import UploadCvFileHandler
from modules.cv.application.use_cases.upsert_cv_detail import UpsertCvDetailHandler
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
from modules.auth.presentation.dependencies import require_session_viewer
from modules.cv.presentation.api import cv_upload_router
from modules.users.domain.enums import Role
from tests.cv.upload_helpers import mock_s3_storage

SESSION_ID = str(uuid4())


@pytest.fixture
def pipeline(tmp_path, monkeypatch, mock_profile_extractor):
    monkeypatch.setattr(
        'modules.cv.application.use_cases.upload_and_extract_cv.schedule_embedding_cv',
        Mock(),
    )
    monkeypatch.setattr(
        'modules.cv.application.use_cases.upload_and_extract_cv.ensure_session_accepts_manual_upload',
        AsyncMock(),
    )
    monkeypatch.setattr(
        'modules.cv.application.use_cases.upload_and_extract_cv.record_manual_cv_import',
        AsyncMock(),
    )
    # In-process background fallback: the durable-queue path needs a real
    # DBConnection for the enqueue SQL update.
    monkeypatch.setattr(
        'core.config.settings.extraction.worker_enabled', False
    )
    candidates = MockCandidateRepository()
    cvs = MockCvRepository()
    files = MockCvFileRepository()
    educations = MockEducationRepository()
    details = UpsertCvDetailHandler(
        candidates,
        cvs,
        MockWorkExperienceRepository(),
        educations,
        MockProjectRepository(),
        MockCertificateRepository(),
        MockSkillRepository(),
        MockCvSkillRepository(),
        MockLanguageRepository(),
        MockCvLanguageRepository(),
    )
    storage = mock_s3_storage()
    handler = UploadAndExtractCvHandler(
        UploadCvFileHandler(candidates, cvs, files, storage),
        ExtractCVHandler(CVFileParser(), mock_profile_extractor),
        details,
        cvs,
        files,
        candidates,
        MagicMock(async_sessionmaker=Mock(side_effect=RuntimeError('No SQL fixture'))),
        scoring_orchestrator=None,
    )
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: handler, provides=UploadAndExtractCvHandler)
    container = make_async_container(provider, FastapiProvider())
    app = create_app(container, routers=[cv_upload_router])
    app.dependency_overrides[require_session_viewer] = lambda: SimpleNamespace(
        id=uuid4(),
        role=Role.HR,
    )
    with TestClient(app) as client:
        yield client, candidates, cvs, files, educations, details


@pytest.mark.parametrize('filename', ['Sample CV.docx', 'Sample CV_pdf.pdf'])
def test_upload_extracts_real_cv_and_schedules_embedding(pipeline, filename, monkeypatch):
    schedule_embedding = Mock()
    monkeypatch.setattr(
        'modules.cv.application.use_cases.upload_and_extract_cv.schedule_embedding_cv',
        schedule_embedding,
    )
    client, candidates, cvs, files, educations, _ = pipeline
    sample = Path(__file__).parents[1] / 'fixtures' / 'cv' / filename
    response = client.post(
        '/api/v1/cvs/upload',
        data={'recruitment_session_id': SESSION_ID},
        files={'file': (filename, sample.read_bytes())},
    )
    assert response.status_code == 201, response.text
    data = response.json()['data']
    assert data['cv_file']['processing_status'] == 'pending'
    assert len(candidates.all_raw()) == 1
    assert len(cvs.all_raw()) == 1
    assert len(files.all_raw()) == 1
    candidate = candidates.all_raw()[0]
    assert candidate.phone_number
    assert str(candidate.id) == data['candidate_id']
    assert cvs.all_raw()[0].processing_status == 'processing'
    schedule_embedding.assert_called_once()
    stored_file = files.all_raw()[0]
    assert stored_file.extracted_text
    assert stored_file.file_name == filename
    assert stored_file.file_path.startswith('s3://')
    assert educations.all_raw()[0].institution == 'Test University'
    assert educations.all_raw()[0].description


def test_corrupt_file_rejected_before_persist(pipeline):
    client, _, cvs, files, _, _ = pipeline
    response = client.post(
        '/api/v1/cvs/upload',
        data={'recruitment_session_id': SESSION_ID},
        files={'file': ('broken.pdf', b'not a PDF')},
    )
    assert response.status_code == 422
    body = response.json()
    assert 'Phát hiện nội dung' in body['detail']
    assert cvs.all_raw() == []
    assert files.all_raw() == []


def test_save_failure_does_not_return_success(pipeline, monkeypatch, caplog):
    client, _, cvs, files, _, details = pipeline
    monkeypatch.setattr(
        details, 'handle', AsyncMock(return_value=Err(RuntimeError('DB failed')))
    )
    sample = Path(__file__).parents[1] / 'fixtures' / 'cv' / 'Sample CV.docx'
    response = client.post(
        '/api/v1/cvs/upload',
        data={'recruitment_session_id': SESSION_ID},
        files={'file': ('cv.docx', sample.read_bytes())},
    )
    assert response.status_code == 201
    assert cvs.all_raw()[0].processing_status == 'failed'
    assert files.all_raw()[0].processing_status == 'failed'
    assert files.all_raw()[0].extracted_text
    assert 'save_cv_detail' in caplog.text
    assert 'DB failed' in caplog.text
    assert 'RuntimeError' in caplog.text
    assert str(cvs.all_raw()[0].id) in caplog.text


@pytest.mark.parametrize(
    ('error_type', 'expected_status'),
    [
        (ExtractionConfigError, 503),
        (ExtractionUnavailableError, 503),
        (ExtractionTimeoutError, 504),
        (ExtractionOutputError, 502),
    ],
)
def test_provider_failure_keeps_text_and_marks_failed(
    pipeline,
    mock_profile_extractor,
    error_type,
    expected_status,
):
    client, _, cvs, files, educations, _ = pipeline

    def fail_extract(text) -> None:
        # Text is committed to the file repository before the provider is called.
        assert files.all_raw()[0].extracted_text == text
        message = 'Safe provider error'
        raise error_type(message)

    mock_profile_extractor.extract.side_effect = fail_extract
    sample = Path(__file__).parents[1] / 'fixtures' / 'cv' / 'Sample CV.docx'
    response = client.post(
        '/api/v1/cvs/upload',
        data={'recruitment_session_id': SESSION_ID},
        files={'file': ('cv.docx', sample.read_bytes())},
    )
    assert response.status_code == 201
    assert files.all_raw()[0].extracted_text
    assert files.all_raw()[0].processing_status == 'failed'
    assert cvs.all_raw()[0].processing_status == 'failed'
    assert educations.all_raw() == []
