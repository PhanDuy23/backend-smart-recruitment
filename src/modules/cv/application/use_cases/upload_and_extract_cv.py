"""Upload a CV to S3/DB, then extract and embed (sync or background)."""

import tempfile
from pathlib import Path
from typing import Any

from simple_result import Err, Ok, Result
from sqlactive import DBConnection

from core.logger import get_app_logger
from modules.ai.embed.embeding_main import build_embed_input, embedding_cv
from modules.ai.extract.application.extract_cv import ExtractCVHandler
from modules.ai.extract.domain.exceptions import ExtractionError
from modules.cv.application.extracted_profile_mapper import map_extracted_profile
from modules.cv.application.manual_cv_intake import record_manual_cv_import
from modules.cv.application.use_cases.upload_cv_file import (
    UploadCvFileCommand,
    UploadCvFileHandler,
    UploadCvFileResult,
)
from modules.cv.application.use_cases.upsert_cv_detail import (
    UpsertCvDetailCommand,
    UpsertCvDetailHandler,
)
from modules.cv.domain.enums import CvProcessingStatus
from modules.cv.domain.interfaces.candidate_repository import CandidateRepositoryABC
from modules.cv.domain.interfaces.cv_file_repository import CvFileRepositoryABC
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.jobs.manual_upload_session import (
    ManualUploadSessionError,
    ensure_session_accepts_manual_upload,
)

logger = get_app_logger('cv.upload')


class CvExtractionError(Exception):
    """The uploaded file could not be parsed or extracted."""


class CvPersistenceError(Exception):
    """Extraction data or processing status could not be persisted."""


def _unwrap[T](result: Result[T, Exception], error_type: type[Exception]) -> T:
    if not result:
        error = result.unwrap_error()
        if isinstance(error, ExtractionError):
            raise error
        raise error_type(str(error)) from error
    return result.unwrap_value()


def _parse_path(command: UploadCvFileCommand) -> Path:
    suffix = Path(command.original_filename).suffix.lower()
    temp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    temp.write(command.file_content)
    temp.close()
    return Path(temp.name)


class UploadAndExtractCvHandler:
    def __init__(
        self,
        upload_handler: UploadCvFileHandler,
        extract_handler: ExtractCVHandler,
        detail_handler: UpsertCvDetailHandler,
        cv_repo: CvRepositoryABC,
        cv_file_repo: CvFileRepositoryABC,
        candidate_repo: CandidateRepositoryABC,
        db_conn: DBConnection,
    ) -> None:
        self._upload = upload_handler
        self._extract = extract_handler
        self._detail = detail_handler
        self._cv_repo = cv_repo
        self._file_repo = cv_file_repo
        self._candidate_repo = candidate_repo
        self._db_conn = db_conn

    async def handle(
        self,
        command: UploadCvFileCommand,
        *,
        background_tasks: Any | None = None,
    ) -> Result[UploadCvFileResult, Exception]:
        try:
            await ensure_session_accepts_manual_upload(
                self._db_conn, command.recruitment_session_id
            )
        except ManualUploadSessionError as error:
            return Err(error)

        uploaded = await self._upload.handle(command)
        if not uploaded:
            error = uploaded.unwrap_error()
            logger.error(
                'CV upload failed',
                step='upload',
                exc_info=(type(error), error, error.__traceback__),
            )
            return Err(error)
        result = uploaded.unwrap_value()
        try:
            await record_manual_cv_import(
                self._db_conn,
                cv_id=result.cv.id,
                cv_file_id=result.cv_file.id,
                filename=result.cv_file.file_name,
                s3_key=result.s3_key,
                recruitment_session_id=result.recruitment_session_id,
            )
        except Exception as error:
            logger.exception(
                'Could not link manual upload to recruitment session',
                cv_id=str(result.cv.id),
            )
            return Err(CvPersistenceError(str(error)))

        if background_tasks is not None:
            background_tasks.add_task(self._process_after_upload, command, result)
            return Ok(result)

        return await self._process_after_upload(command, result)

    async def _process_after_upload(
        self,
        command: UploadCvFileCommand,
        result: UploadCvFileResult,
    ) -> Result[UploadCvFileResult, Exception]:
        parse_path: Path | None = None
        step = 'set_processing_status'
        try:
            parse_path = _parse_path(command)
            await self._set_status(result, CvProcessingStatus.PROCESSING)
            step = 'parse'
            parsed = await self._extract.parse(parse_path)
            text = _unwrap(parsed, CvExtractionError)
            result.cv_file.extracted_text = text
            step = 'save_extracted_text'
            await self._update_file(result)
            step = 'extract'
            extracted = await self._extract.extract_text(text)
            profile = _unwrap(extracted, CvExtractionError)
            step = 'map_extracted_profile'
            dto = map_extracted_profile(
                profile, candidate=result.candidate, cv=result.cv
            )
            step = 'save_cv_detail'
            saved = await self._detail.handle(
                UpsertCvDetailCommand(
                    cv_detail=dto,
                    updated_by=command.created_by,
                    reuse_candidate_cv=True,
                    recruitment_session_id=command.recruitment_session_id,
                )
            )
            detail = _unwrap(saved, CvPersistenceError)
            temporary_cv_id = result.cv.id
            temporary_candidate_id = result.candidate.id
            if detail.cv.id != temporary_cv_id:
                result.cv_file.cv_id = detail.cv.id
                await self._update_file(result)
            result.candidate = detail.candidate
            result.cv = detail.cv
            step = 'embed'
            try:
                embed_dto = dto.model_copy(update={'id': str(detail.cv.id)})
                await embedding_cv(build_embed_input(embed_dto), self._db_conn)
            except Exception:
                logger.exception(
                    'CV embedding failed, search index may be stale',
                    cv_id=str(result.cv.id),
                )
            step = 'set_completed_status'
            await self._set_status(result, CvProcessingStatus.COMPLETED)
            if detail.cv.id != temporary_cv_id:
                await self._cv_repo.delete(temporary_cv_id)
            if temporary_candidate_id != detail.candidate.id:
                if not await self._cv_repo.all_by_candidate(temporary_candidate_id):
                    await self._candidate_repo.delete(temporary_candidate_id)
        except Exception as error:
            logger.exception(
                'CV processing failed',
                step=step,
                cv_id=str(result.cv.id),
                cv_file_id=str(result.cv_file.id),
            )
            try:
                await self._set_status(result, CvProcessingStatus.FAILED)
            except Exception as status_error:
                logger.exception(
                    'Could not mark CV as failed',
                    step='set_failed_status',
                    failed_step=step,
                    cv_id=str(result.cv.id),
                    cv_file_id=str(result.cv_file.id),
                )
                message = (
                    'CV processing failed and its failure status could not be saved.'
                )
                return Err(CvPersistenceError(message, error, status_error))
            if isinstance(
                error, (CvExtractionError, CvPersistenceError, ExtractionError)
            ):
                return Err(error)
            return Err(CvPersistenceError(str(error)))
        finally:
            if parse_path is not None:
                parse_path.unlink(missing_ok=True)
        return Ok(result)

    async def _update_file(self, result: UploadCvFileResult) -> None:
        updated = await self._file_repo.update(result.cv_file)
        if updated is None:
            message = 'Uploaded CV file no longer exists.'
            raise CvPersistenceError(message)
        result.cv_file = updated

    async def _set_status(
        self,
        result: UploadCvFileResult,
        status: CvProcessingStatus,
    ) -> None:
        result.cv.processing_status = status
        result.cv_file.processing_status = status
        updated = await self._cv_repo.update(result.cv)
        if updated is None:
            message = 'Uploaded CV no longer exists.'
            raise CvPersistenceError(message)
        result.cv = updated
        await self._update_file(result)
