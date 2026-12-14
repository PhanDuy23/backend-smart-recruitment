import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import httpx
import pytest
from dishka import Provider, Scope, make_async_container
from pydantic import Secret
from sqlactive import DBConnection

from core.config import ExtractionConfig
from modules.ai.extract.application.extract_cv import ExtractCVHandler
from modules.ai.extract.di import get_ocr_service, get_text_parser
from modules.ai.extract.domain.interfaces import ProfileExtractorABC, TextParserABC
from modules.ai.extract.infrastructure.extractors.gemini_extractor import (
    GeminiProfileExtractor,
)
from modules.cv.application.use_cases.upload_and_extract_cv import (
    UploadAndExtractCvHandler,
)
from modules.cv.application.use_cases.upload_cv_file import UploadCvFileCommand
from modules.cv.di import cv_file_provider
from modules.cv.infrastructure.persistence.models.orm import BaseModel
from modules.cv.infrastructure.persistence.repositories.certificate_repository import (
    SQLCertificateRepository,
)
from modules.cv.infrastructure.persistence.repositories.education_repository import (
    SQLEducationRepository,
)
from modules.cv.infrastructure.persistence.repositories.project_repository import (
    SQLProjectRepository,
)
from modules.cv.infrastructure.persistence.repositories.work_experience_repository import (
    SQLWorkExperienceRepository,
)
from modules.scoring.di import scoring_provider


@pytest.mark.asyncio
async def test_upload_with_mock_gemini_persists_structured_sections(
    tmp_path, monkeypatch
):
    seen_text = []
    schedule_embedding = Mock()
    monkeypatch.setattr(
        'modules.cv.application.use_cases.upload_and_extract_cv.schedule_embedding_cv',
        schedule_embedding,
    )
    monkeypatch.setattr(
        'modules.cv.application.use_cases.upload_and_extract_cv.ensure_session_accepts_manual_upload',
        AsyncMock(),
    )
    monkeypatch.setattr(
        'modules.cv.application.use_cases.upload_and_extract_cv.record_manual_cv_import',
        AsyncMock(),
    )
    monkeypatch.setattr(
        'modules.cv.application.use_cases.upload_cv_file.S3CvStorage.put',
        AsyncMock(),
    )
    monkeypatch.setattr(
        'modules.cv.application.use_cases.upload_cv_file.S3CvStorage.configured',
        lambda self: None,
    )

    def respond(request) -> httpx.Response:
        body = json.loads(request.content)
        seen_text.append(body['contents'][0]['parts'][0]['text'])
        data = {
            'candidate': {'full_name': 'Test Candidate', 'email': 'test@example.com'},
            'skills': [{'name': 'Python'}],
            'languages': [{'name': 'English', 'proficiency': 'advanced'}],
            'projects': [
                {
                    'name': 'API project',
                    'start_date': '2024-01-01',
                    'end_date': '2024-06-30',
                    'github_url': 'https://github.com/test/api-project',
                }
            ],
            'educations': [{'institution': 'Test University', 'gpa': '3.5'}],
            'work_experiences': [
                {
                    'company_name': 'Test Company',
                    'is_current': True,
                    'start_date': '2024-01-01',
                    'employment_type': 'FULL_TIME',
                    'responsibilities': 'Xay dung API bang Python va Docker',
                    'skills_used': ['Python', 'Docker'],
                }
            ],
            'certificates': [{'name': 'Test certificate', 'credential_id': 'CERT-123'}],
        }
        return httpx.Response(
            200,
            json={
                'candidates': [
                    {
                        'finishReason': 'STOP',
                        'content': {'parts': [{'text': json.dumps(data)}]},
                    }
                ]
            },
        )

    conn = DBConnection('sqlite+aiosqlite:///:memory:')
    await conn.init_db(BaseModel)
    adapter = GeminiProfileExtractor(
        ExtractionConfig(api_key=Secret('test-key')),
        transport=httpx.MockTransport(respond),
    )
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: conn, provides=DBConnection)
    provider.provide(lambda: adapter, provides=ProfileExtractorABC)
    provider.provide(get_ocr_service)
    provider.provide(get_text_parser, provides=TextParserABC)
    provider.provide(ExtractCVHandler)
    container = make_async_container(provider, cv_file_provider, scoring_provider)
    try:
        handler = await container.get(UploadAndExtractCvHandler)
        sample = Path(__file__).parents[1] / 'fixtures' / 'cv' / 'Sample CV.docx'
        result = await handler.handle(
            UploadCvFileCommand(
                original_filename=sample.name,
                file_content=sample.read_bytes(),
                recruitment_session_id=uuid4(),
            )
        )
        assert result, str(result.unwrap_error()) if not result else ''
        uploaded = result.unwrap_value()
        assert uploaded.candidate.full_name == 'Test Candidate'
        assert uploaded.cv_file.extracted_text == seen_text[0]
        assert uploaded.cv_file.processing_status.value == 'processing'
        schedule_embedding.assert_called_once()
        education = (await SQLEducationRepository(conn).all_by_cv(uploaded.cv.id))[0]
        assert education.institution == 'Test University'
        certificate = (await SQLCertificateRepository(conn).all_by_cv(uploaded.cv.id))[
            0
        ]
        assert certificate.credential_id == 'CERT-123'
        work = (
            await SQLWorkExperienceRepository(conn).all_by_cv(uploaded.cv.id)
        )[0]
        # v2: enum SCREAMING_CASE + canonical từ skills_used của LLM
        assert work.employment_type.value == 'FULL_TIME'
        assert 'python' in (work.skills_canonical or [])
        assert 'docker' in (work.skills_canonical or [])
        assert work.duration_months is not None and work.duration_months > 12
        project = (await SQLProjectRepository(conn).all_by_cv(uploaded.cv.id))[0]
        assert project.has_public_repo is True
        assert project.duration_months == 5
    finally:
        await container.close()
        await conn.close()
