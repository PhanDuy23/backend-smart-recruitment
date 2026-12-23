from importlib import import_module
from pathlib import Path
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from dishka import Provider, Scope, make_async_container
from sqlactive import DBConnection

from modules.ai.extract.di import provider as extract_provider
from modules.cv.application.use_cases.upload_and_extract_cv import (
    UploadAndExtractCvHandler,
)
from modules.cv.application.use_cases.upload_cv_file import UploadCvFileCommand
from modules.cv.di import cv_file_provider
from modules.cv.infrastructure.persistence.models.orm import BaseModel
from modules.cv.infrastructure.persistence.repositories.candidate_repository import (
    SQLCandidateRepository,
)
from modules.cv.infrastructure.persistence.repositories.cv_file_repository import (
    SQLCvFileRepository,
)
from modules.cv.infrastructure.persistence.repositories.cv_repository import (
    SQLCvRepository,
)
from modules.cv.infrastructure.persistence.repositories.language_repository import (
    SQLLanguageRepository,
)
from modules.cv.infrastructure.persistence.repositories.skill_repository import (
    SQLSkillRepository,
)
from modules.scoring.di import scoring_provider


@pytest.mark.asyncio
async def test_real_sql_repositories_upload_extract_and_query(
    tmp_path,
    monkeypatch,
    mock_profile_extractor,
) -> None:
    session_id = uuid4()
    schedule_embedding = Mock()
    monkeypatch.setattr(
        'modules.cv.application.use_cases.upload_and_extract_cv.schedule_embedding_cv',
        schedule_embedding,
    )
    monkeypatch.setattr('core.config.settings.extraction.worker_enabled', False)
    monkeypatch.setattr(
        'modules.ai.extract.di.GeminiProfileExtractor',
        lambda _config: mock_profile_extractor,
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
    conn = DBConnection('sqlite+aiosqlite:///:memory:')
    await conn.init_db(BaseModel)
    db_provider = Provider(scope=Scope.APP)
    db_provider.provide(lambda: conn, provides=DBConnection)
    container = make_async_container(
        db_provider, cv_file_provider, extract_provider, scoring_provider
    )
    try:
        handler = await container.get(UploadAndExtractCvHandler)
        sample = Path(__file__).parents[1] / 'fixtures' / 'cv' / 'Sample CV.docx'

        result = await handler.handle(
            UploadCvFileCommand(
                original_filename=sample.name,
                file_content=sample.read_bytes(),
                recruitment_session_id=session_id,
            )
        )
        assert result, str(result.unwrap_error()) if not result else ''
        uploaded = result.unwrap_value()
        assert uploaded.cv.processing_status.value == 'processing'
        schedule_embedding.assert_called_once()
        assert uploaded.cv_file.extracted_text
        candidates = SQLCandidateRepository(conn)
        email_match = await candidates.get_by_email(uploaded.candidate.email)
        phone_match = await candidates.get_by_phone(uploaded.candidate.phone_number)
        assert email_match.id == uploaded.candidate.id
        assert phone_match.id == uploaded.candidate.id
        assert await candidates.get_by_phone('0000000000') is None
        assert await candidates.get_by_email('missing@example.com') is None
        assert (
            len(await SQLCvRepository(conn).all_by_candidate(uploaded.candidate.id))
            == 1
        )
        assert len(await SQLCvFileRepository(conn).all_by_cv(uploaded.cv.id)) == 1
        skill_repo = SQLSkillRepository(conn)
        first_skill = await skill_repo.get_or_create('Regression skill', 'backend')
        assert (
            await skill_repo.get_or_create('Regression skill', 'backend')
        ).id == first_skill.id
        language_repo = SQLLanguageRepository(conn)
        first_language = await language_repo.get_or_create('Regression language', 'en')
        assert (
            await language_repo.get_or_create('Regression language', 'en')
        ).id == first_language.id
        # Re-uploading in the same session reuses the candidate's CV and makes the latest file primary.
        repeated = await handler.handle(
            UploadCvFileCommand(
                original_filename=sample.name,
                file_content=sample.read_bytes(),
                recruitment_session_id=session_id,
            )
        )
        assert repeated, str(repeated.unwrap_error()) if not repeated else ''
        replacement = repeated.unwrap_value()
        assert replacement.cv.id == uploaded.cv.id
        assert replacement.candidate.id == uploaded.candidate.id
        assert replacement.cv_file.cv_id == uploaded.cv.id
        assert replacement.cv_file.processing_status.value == 'processing'
        assert replacement.cv_file.id != uploaded.cv_file.id
        assert replacement.cv_file.is_primary is True
        assert (
            len(await SQLCvRepository(conn).all_by_candidate(uploaded.candidate.id))
            == 1
        )
        files_after_second = await SQLCvFileRepository(conn).all_by_cv(uploaded.cv.id)
        assert len(files_after_second) == 2
        primary_ids = [f.id for f in files_after_second if f.is_primary]
        assert primary_ids == [replacement.cv_file.id]
        assert await candidates.count() == 1
        # Legacy duplicate CVs in the same session reuse the completed CV without deleting legacy rows.
        legacy = uploaded.cv.model_copy(
            update={
                'id': uuid4(),
                'processing_status': uploaded.cv.processing_status.FAILED,
            }
        )
        await SQLCvRepository(conn).create(legacy)
        repeated_again = await handler.handle(
            UploadCvFileCommand(
                original_filename=sample.name,
                file_content=sample.read_bytes(),
                recruitment_session_id=session_id,
            )
        )
        assert repeated_again, (
            str(repeated_again.unwrap_error()) if not repeated_again else ''
        )
        assert repeated_again.unwrap_value().cv.id == uploaded.cv.id
        assert (
            len(await SQLCvRepository(conn).all_by_candidate(uploaded.candidate.id))
            == 2
        )
        assert await SQLCvRepository(conn).get_by_id(legacy.id) is not None
        # Uploading in a different recruitment session creates a separate CV for the same candidate.
        other_session = await handler.handle(
            UploadCvFileCommand(
                original_filename=sample.name,
                file_content=sample.read_bytes(),
                recruitment_session_id=uuid4(),
            )
        )
        assert other_session, (
            str(other_session.unwrap_error()) if not other_session else ''
        )
        other_cv = other_session.unwrap_value()
        assert other_cv.candidate.id == uploaded.candidate.id
        assert other_cv.cv.id != uploaded.cv.id
        assert other_cv.cv.id != legacy.id
        assert (
            len(await SQLCvRepository(conn).all_by_candidate(uploaded.candidate.id))
            == 3
        )
        await _check_child_queries(conn, uploaded.cv.id)
    finally:
        await container.close()
        await conn.close()


async def _check_child_queries(conn, cv_id) -> None:
    for module_name, class_name in (
        ('work_experience', 'SQLWorkExperienceRepository'),
        ('education', 'SQLEducationRepository'),
        ('project', 'SQLProjectRepository'),
        ('certificate', 'SQLCertificateRepository'),
        ('cv_skill', 'SQLCvSkillRepository'),
        ('cv_language', 'SQLCvLanguageRepository'),
    ):
        module = import_module(
            f'modules.cv.infrastructure.persistence.repositories.{module_name}_repository',
        )
        repo = getattr(module, class_name)(conn)
        assert isinstance(await repo.all_by_cv(cv_id), list)
        await repo.delete_by_cv(cv_id)
        assert await repo.all_by_cv(cv_id) == []


class _NoBackgroundTasks:
    """Sentinel object: its presence enables the durable-queue path."""


@pytest.mark.asyncio
async def test_upload_records_job_for_durable_worker(
    tmp_path,
    monkeypatch,
    mock_profile_extractor,
) -> None:
    """With the worker enabled, an upload must queue job.requested_by so the
    durable worker can claim it and clean it up after crashes."""
    session_id = uuid4()
    actor_id = uuid4()
    monkeypatch.setattr(
        'modules.ai.extract.di.GeminiProfileExtractor',
        lambda _config: mock_profile_extractor,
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
    # The durable-queue path is gated by this flag (locally disabled in .env).
    monkeypatch.setattr(
        'core.config.settings.extraction.worker_enabled', True
    )
    conn = DBConnection('sqlite+aiosqlite:///:memory:')
    await conn.init_db(BaseModel)
    db_provider = Provider(scope=Scope.APP)
    db_provider.provide(lambda: conn, provides=DBConnection)
    container = make_async_container(
        db_provider, cv_file_provider, extract_provider, scoring_provider
    )
    try:
        handler = await container.get(UploadAndExtractCvHandler)
        sample = Path(__file__).parents[1] / 'fixtures' / 'cv' / 'Sample CV.docx'

        result = await handler.handle(
            UploadCvFileCommand(
                original_filename=sample.name,
                file_content=sample.read_bytes(),
                recruitment_session_id=session_id,
                created_by=actor_id,
            ),
            background_tasks=_NoBackgroundTasks(),
        )
        assert result, str(result.unwrap_error()) if not result else ''
        uploaded = result.unwrap_value()
        # Nothing is extracted in-process; the file waits for the worker.
        assert uploaded.cv_file.processing_status.value == 'pending'
        assert uploaded.cv_file.extracted_text is None
        assert uploaded.cv.processing_status.value == 'pending'

        row = await SQLCvFileRepository(conn).get_by_id(uploaded.cv_file.id)
        job = (row.extraction_report or {}).get('job')
        assert job and job['requested_by'] == str(actor_id)
        assert (row.extraction_report or {}).get('stage') == 'queued'
        # No candidate contact merge happened yet (upload-only placeholder).
        assert uploaded.candidate.full_name == 'Sample CV'
    finally:
        await container.close()
        await conn.close()
