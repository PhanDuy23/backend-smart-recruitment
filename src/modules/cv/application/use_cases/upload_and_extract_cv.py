"""Upload a CV and persist extracted information before returning to the client."""

import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import UUID

from modules.scoring.application.cv_scoring_orchestrator import CvScoringOrchestrator

from simple_result import Err, Ok, Result
from sqlactive import DBConnection

from core.config import settings
from core.logger import get_app_logger
from modules.ai.embed.embeding_main import build_embed_input
from modules.ai.embed.schedule_embed import schedule_embedding_cv
from modules.ai.extract.application.extract_cv import ExtractCVHandler
from modules.ai.extract.domain.exceptions import ExtractionError
from modules.cv.application.extracted_profile_mapper import map_extracted_profile
from modules.cv.application.extraction_detail_writer import ExtractionDetailWriter
from modules.cv.application.manual_cv_intake import record_manual_cv_import
from modules.cv.application.services.cv_enrichment import (
    CvEnrichmentService,
    build_structured_json,
)
from modules.cv.application.services.extraction_baseline import (
    build_extraction_baseline,
    extraction_baseline_json_is_unset,
)
from modules.cv.application.services.cv_processing_errors import (
    build_cv_processing_failure_report,
    user_facing_cv_processing_error,
)
from modules.cv.application.services.cv_processing_state import (
    persist_cv_processing_state,
)
from modules.cv.application.services.extraction_report_llm import (
    apply_extraction_metrics,
)
from modules.cv.application.use_cases.upload_cv_file import (
    UploadCvFileCommand,
    UploadCvFileHandler,
    UploadCvFileResult,
)
from modules.cv.application.use_cases.upsert_cv_detail import (
    UpsertCvDetailCommand,
)
from modules.cv.domain.enums import CvProcessingStatus, CvStatus
from modules.cv.domain.interfaces.candidate_repository import CandidateRepositoryABC
from modules.cv.domain.interfaces.cv_file_repository import CvFileRepositoryABC
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.recruitment_sessions.manual_upload_session import (
    ManualUploadSessionError,
    ensure_session_accepts_manual_upload,
)

logger = get_app_logger('cv.upload')

_UNSET = object()


def _error_reason_from_report(report: dict[str, Any]) -> str | None:
    err = report.get('error')
    if not isinstance(err, dict):
        return None
    message = err.get('message') or err.get('type')
    return str(message).strip() if message else None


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


class UploadAndExtractCvHandler:
    def __init__(
        self,
        upload_handler: UploadCvFileHandler,
        extract_handler: ExtractCVHandler,
        detail_handler: ExtractionDetailWriter,
        cv_repo: CvRepositoryABC,
        cv_file_repo: CvFileRepositoryABC,
        candidate_repo: CandidateRepositoryABC,
        db_conn: DBConnection,
        scoring_orchestrator: CvScoringOrchestrator,
    ) -> None:
        self._upload = upload_handler
        self._extract = extract_handler
        self._detail = detail_handler
        self._cv_repo = cv_repo
        self._file_repo = cv_file_repo
        self._candidate_repo = candidate_repo
        self._db_conn = db_conn
        self._scoring = scoring_orchestrator

    async def handle(
        self,
        command: UploadCvFileCommand,
        *,
        background_tasks: Any | None = None,
    ) -> Result[UploadCvFileResult, Exception]:
        try:
            await ensure_session_accepts_manual_upload(
                self._db_conn, command.recruitment_session_id, actor_id=command.created_by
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
                actor_id=command.created_by,
            )
        except Exception as error:
            logger.exception(
                'Could not link manual upload to recruitment session',
                cv_id=str(result.cv.id),
            )
            return Err(CvPersistenceError(str(error)))
        if (
            background_tasks is not None
            and command.created_by is not None
            and settings.extraction.worker_enabled
        ):
            await self._enqueue_background_extraction(result, command.created_by)
            return Ok(result)
        if background_tasks is not None:
            background_tasks.add_task(self._process_after_upload, command, result)
            return Ok(result)
        return await self._process_after_upload(command, result)

    async def _enqueue_background_extraction(
        self, result: UploadCvFileResult, requested_by: uuid.UUID
    ) -> None:
        """Hand the fresh manual upload to the durable worker queue.

        The file is already PENDING; recording ``job.requested_by`` makes it
        claimable by ``CvExtractionWorker``. If the process dies before the
        worker claims it, the file keeps ``job`` and the worker's stale-file
        cleanup can fail it visibly instead of leaving it PENDING forever.
        """
        from sqlalchemy import select as sa_select
        from sqlalchemy import update as sa_update

        from modules.cv.infrastructure.persistence.models.tables.cv_file import (
            CvFileModel,
        )

        async with self._db_conn.async_sessionmaker() as session, session.begin():
            row = (
                await session.execute(
                    sa_select(CvFileModel.extraction_report).where(
                        CvFileModel.id == result.cv_file.id
                    )
                )
            ).scalar_one_or_none()
            report = dict(row or {})
            if report.get('job'):
                return
            report.update(
                stage='queued',
                error=None,
                job={
                    'requested_by': str(requested_by),
                    'queued_at': datetime.now(UTC).isoformat(),
                },
            )
            await session.execute(
                sa_update(CvFileModel)
                .where(CvFileModel.id == result.cv_file.id)
                .values(extraction_report=report)
            )
        result.cv_file.extraction_report = report

    async def _evaluate_depth(self, cv_id, enriched_profile) -> dict[str, Any] | None:
        """Đánh giá chiều sâu work/project bằng LLM rubric rồi UPDATE rows."""
        import asyncio
        from uuid import UUID as _UUID

        from sqlalchemy import select as sa_select

        from modules.ai.extract.application.services.depth_evaluation import (
            DepthEntry,
            DepthEvaluationResult,
            DepthEvaluationService,
        )
        from modules.cv.infrastructure.persistence.models.tables.project import (
            ProjectModel,
        )
        from modules.cv.infrastructure.persistence.models.tables.work_experience import (
            WorkExperienceModel,
        )

        assert isinstance(cv_id, _UUID)

        def _text(*parts) -> str:
            return '\n'.join(part for part in parts if part) or '(no text)'

        entries: list[DepthEntry] = []
        async with self._db_conn.async_sessionmaker() as db:
            works = (
                (
                    await db.execute(
                        sa_select(WorkExperienceModel)
                        .where(WorkExperienceModel.cv_id == cv_id)
                        .order_by(WorkExperienceModel.created_at, WorkExperienceModel.id)
                    )
                )
                .scalars()
                .all()
            )
            for row in works:
                entries.append(
                    DepthEntry(
                        kind='work',
                        position_or_role=row.position,
                        company_or_name=row.company_name,
                        text=_text(
                            row.description, row.responsibilities, row.achievements
                        ),
                    )
                )
            projects = (
                (
                    await db.execute(
                        sa_select(ProjectModel)
                        .where(ProjectModel.cv_id == cv_id)
                        .order_by(ProjectModel.created_at, ProjectModel.id)
                    )
                )
                .scalars()
                .all()
            )
            for row in projects:
                entries.append(
                    DepthEntry(
                        kind='project',
                        position_or_role=row.role,
                        company_or_name=row.name,
                        text=_text(
                            row.description, row.responsibilities, row.achievements
                        ),
                    )
                )
        if not entries:
            return None

        service = DepthEvaluationService()
        targets = [*works, *projects]

        def _run_batch(batch: list[DepthEntry]):
            return service.evaluate(batch)

        def _fallback_result() -> DepthEvaluationResult:
            return DepthEvaluationResult(
                technical_complexity_score=2,
                impact_score=2,
                ownership_level='Executor',
                evidence_quote='',
            )

        results, generated = await asyncio.to_thread(_run_batch, entries)
        llm_call = generated.to_llm_call('cv_depth') if generated else None

        if len(results) != len(targets):
            logger.warning(
                'Depth evaluation count mismatch; retrying once.',
                expected=len(targets),
                got=len(results),
            )
            results, generated_retry = await asyncio.to_thread(_run_batch, entries)
            if generated_retry:
                llm_call = generated_retry.to_llm_call('cv_depth')

        final_results: list[DepthEvaluationResult] = []
        for idx in range(len(targets)):
            if idx < len(results):
                final_results.append(results[idx])
                continue
            logger.warning(
                'Depth evaluation missing index; evaluating single entry.',
                index=idx,
            )
            try:
                single, _ = await asyncio.to_thread(_run_batch, [entries[idx]])
                final_results.append(single[0] if single else _fallback_result())
            except Exception:
                final_results.append(_fallback_result())

        async with self._db_conn.async_sessionmaker() as db, db.begin():
            for row, result in zip(targets, final_results, strict=True):
                row.depth_evaluation = result.model_dump()
            db.add_all(targets)
        return llm_call

    async def _score_cv(self, cv_id: 'UUID') -> None:
        """Chấm điểm CV sau extract; chỉ sau bước này mới set processing completed."""
        if self._scoring is None:
            await persist_cv_processing_state(
                self._db_conn,
                cv_id,
                processing_status=CvProcessingStatus.COMPLETED,
                error_reason=None,
                business_status=CvStatus.ACTIVE,
            )
            return
        async with self._db_conn.async_sessionmaker() as session, session.begin():
            await self._scoring.run(cv_id, session)
        await persist_cv_processing_state(
            self._db_conn,
            cv_id,
            processing_status=CvProcessingStatus.COMPLETED,
            error_reason=None,
            business_status=CvStatus.ACTIVE,
        )

    async def _process_after_upload(
        self, command: UploadCvFileCommand, result: UploadCvFileResult
    ) -> Result[UploadCvFileResult, Exception]:
        suffix = Path(command.original_filename).suffix.lower()
        try:
            with tempfile.TemporaryDirectory(prefix='cv-upload-') as root:
                path = Path(root) / ('source' + suffix)
                path.write_bytes(command.file_content)
                return await self.process(
                    result, updated_by=command.created_by, parse_path=path
                )
        except OSError as error:
            logger.exception(
                'Could not prepare local CV parse source',
                cv_file_id=str(result.cv_file.id),
            )
            report = dict(result.cv_file.extraction_report or {})
            failure = build_cv_processing_failure_report(
                step='create_parse_source', error=error
            )
            report.update(stage='failed', error=failure)
            result.cv_file.extraction_report = report
            try:
                await self._set_status(
                    result,
                    CvProcessingStatus.FAILED,
                    error_reason=_error_reason_from_report(report)
                    or failure['message'],
                )
            except Exception as status_error:
                return Err(
                    CvPersistenceError(
                        'Could not record parse-source failure.', error, status_error
                    )
                )
            return Err(
                CvPersistenceError('Could not prepare uploaded CV for extraction.')
            )

    async def process(
        self,
        result: UploadCvFileResult,
        *,
        updated_by=None,
        parse_path: Path | None = None,
        confirmed_text: str | None = None,
        reuse_candidate_cv: bool = True,
        authorize=None,
    ) -> Result[UploadCvFileResult, Exception]:
        step = 'set_processing_status'
        report = dict(result.cv_file.extraction_report or {})
        pipeline_started_at = datetime.now(UTC).isoformat()
        llm_calls: list[dict[str, Any]] = []
        llm_model: str | None = settings.extraction.model
        parse_ms: float | None = None
        persist_ms: float | None = None
        try:
            if updated_by is not None and not (report.get('job') or {}).get(
                'requested_by'
            ):
                # In-process background fallback: record the owner so the
                # durable worker can fail this run visibly (not silently
                # repeat Gemini) if the process dies mid-extraction.
                report['job'] = {
                    'requested_by': str(updated_by),
                    'queued_at': datetime.now(UTC).isoformat(),
                }
            report.update(stage='parsing', error=None)
            result.cv_file.extraction_report = report
            await self._set_status(
                result, CvProcessingStatus.PROCESSING, error_reason=None
            )
            step = 'parse'
            parse_started = monotonic()
            if confirmed_text is None:
                parsed = await self._extract.parse_document(
                    parse_path or Path(result.cv_file.file_path)
                )
                document = _unwrap(parsed, CvExtractionError)
                text = document.text
                report.update(
                    ocr=document.ocr_report, needs_review=document.needs_review
                )
            else:
                text = confirmed_text
                report['needs_review'] = False
            parse_ms = round((monotonic() - parse_started) * 1000, 1)
            result.cv_file.extracted_text = text
            if authorize is not None:
                await authorize()
            result.cv_file.extraction_report = dict(report)
            # Preserve parsed text even when Gemini or detail persistence fails.
            step = 'save_extracted_text'
            await self._update_file(result)
            if report.get('needs_review'):
                report['stage'] = 'awaiting_review'
                result.cv_file.extraction_report = dict(report)
                await self._set_status(result, CvProcessingStatus.REVIEW_REQUIRED)
                return Ok(
                    result
                )  # No Gemini, candidate merge, detail write, or embedding.
            step = 'extract'
            report['stage'] = 'extracting'
            result.cv_file.extraction_report = dict(report)
            await self._update_file(result)
            extracted = await self._extract.extract_text(text)
            profile = _unwrap(extracted, CvExtractionError)
            llm_calls.extend(profile.extraction_llm_calls)
            if authorize is not None:
                await authorize()
            step = 'enrich_profile'
            enricher = CvEnrichmentService()
            enriched_profile, proven, stats, flags = enricher.enrich(profile)
            step = 'map_extracted_profile'
            dto = map_extracted_profile(
                enriched_profile,
                candidate=result.candidate,
                cv=result.cv,
                experience_stats=stats,
            )
            step = 'save_cv_detail'
            persist_started = monotonic()
            saved = await self._detail.handle(
                UpsertCvDetailCommand(
                    cv_detail=dto,
                    updated_by=updated_by,
                    reuse_candidate_cv=reuse_candidate_cv,
                    recruitment_session_id=result.recruitment_session_id,
                    preserve_processing_state=True,
                )
            )
            persist_ms = round((monotonic() - persist_started) * 1000, 1)
            detail = _unwrap(saved, CvPersistenceError)
            logger.info(
                'CV detail saved',
                cv_id=str(detail.cv.id),
                candidate_id=str(detail.candidate.id) if detail.candidate else None,
                candidate_name=detail.candidate.full_name if detail.candidate else None,
            )
            temporary_cv_id = result.cv.id
            temporary_candidate_id = result.candidate.id
            if detail.cv.id != temporary_cv_id:
                from sqlalchemy import update as sa_update

                from modules.cv.infrastructure.persistence.models.tables.cv_file import (
                    CvFileModel,
                )
                from modules.email_cv.models import GmailCvImport

                async with self._db_conn.async_sessionmaker() as session, session.begin():
                    # Hạ các file cũ của CV xuống phụ để file mới tải lên luôn là bản chính (latest CV).
                    await session.execute(
                        sa_update(CvFileModel)
                        .where(
                            CvFileModel.cv_id == detail.cv.id,
                            CvFileModel.id != result.cv_file.id,
                        )
                        .values(is_primary=False)
                    )
                    # Cập nhật bản ghi import trỏ về CV tái sử dụng trước khi xóa CV tạm.
                    await session.execute(
                        sa_update(GmailCvImport)
                        .where(GmailCvImport.cv_file_id == result.cv_file.id)
                        .values(cv_id=detail.cv.id)
                    )
                result.cv_file.cv_id = detail.cv.id
                result.cv_file.is_primary = True
                await self._update_file(result)
            result.candidate = detail.candidate
            result.cv = detail.cv
            step = 'save_cv_structured_json'
            try:
                structured = build_structured_json(
                    enriched_profile, proven, stats, flags
                )
                baseline_dto = dto.model_copy(update={'id': str(detail.cv.id)})
                extraction_baseline = build_extraction_baseline(baseline_dto)
                logger.info(
                    'extraction_baseline_json ready to persist',
                    cv_id=str(detail.cv.id),
                    extraction_baseline_json=extraction_baseline,
                    work_experience_count=len(
                        extraction_baseline.get('work_experiences') or []
                    ),
                    skill_count=len(extraction_baseline.get('skills') or []),
                )
                from sqlalchemy import update as sa_update

                from modules.cv.infrastructure.persistence.models.tables.cv import (
                    CvModel,
                )

                async with self._db_conn.async_sessionmaker() as session, session.begin():
                    structured_result = await session.execute(
                        sa_update(CvModel)
                        .where(CvModel.id == detail.cv.id)
                        .values(
                            cv_structured_json=structured,
                            experience_stats=structured['experience_stats'],
                            proven_skills=structured['proven_skills'],
                            red_flags=structured['red_flags'],
                            total_months_of_experience=dto.total_months_of_experience,
                        )
                    )
                    baseline_result = await session.execute(
                        sa_update(CvModel)
                        .where(
                            CvModel.id == detail.cv.id,
                            extraction_baseline_json_is_unset(
                                CvModel.extraction_baseline_json
                            ),
                        )
                        .values(extraction_baseline_json=extraction_baseline)
                    )
                    logger.info(
                        'cv snapshot UPDATE rowcount',
                        cv_id=str(detail.cv.id),
                        cv_structured_json_rows=structured_result.rowcount,
                        extraction_baseline_json_rows=baseline_result.rowcount,
                    )
                    if baseline_result.rowcount == 0:
                        logger.warning(
                            'extraction_baseline_json not written '
                            '(row already has baseline snapshot)',
                            cv_id=str(detail.cv.id),
                        )
            except Exception as error:
                logger.warning(
                    'cv_structured_json snapshot could not be saved; '
                    'CV detail is still complete.',
                    cv_id=str(detail.cv.id),
                    error_type=type(error).__name__,
                    error=str(error),
                    exc_info=(type(error), error, error.__traceback__),
                )
            step = 'depth_evaluation'
            try:
                depth_call = await self._evaluate_depth(
                    detail.cv.id, enriched_profile
                )
                if depth_call:
                    llm_calls.append(depth_call)
            except Exception as error:
                # Không fail job — depth_evaluation có thể backfill sau.
                logger.warning(
                    'Depth evaluation failed; entries keep NULL depth.',
                    cv_id=str(detail.cv.id),
                    error_type=type(error).__name__,
                )
            timing: dict[str, Any] = {'pipeline_started_at': pipeline_started_at}
            if parse_ms is not None:
                timing['parse_ms'] = parse_ms
            if persist_ms is not None:
                timing['persist_ms'] = persist_ms
            timing['pipeline_finished_at'] = datetime.now(UTC).isoformat()
            report = apply_extraction_metrics(
                report,
                llm_calls=llm_calls,
                model=llm_model,
                timing=timing,
            )
            step = 'embed'
            report.update(stage='embedding', needs_review=False)
            result.cv_file.extraction_report = dict(report)
            await self._update_file(result)
            await self._set_status(
                result,
                CvProcessingStatus.PROCESSING,
                error_reason=None,
                business_status=CvStatus.ACTIVE,
            )
            embed_dto = dto.model_copy(update={'id': str(detail.cv.id)})
            schedule_embedding_cv(
                self._db_conn,
                build_embed_input(embed_dto),
            )
            logger.info(
                'CV extract saved; embedding scheduled',
                cv_id=str(result.cv.id),
                candidate_id=str(result.candidate.id) if result.candidate else None,
            )
            step = 'score_cv'
            try:
                await self._score_cv(detail.cv.id)
            except Exception as score_err:
                # Scoring failure không làm fail pipeline — embedding vẫn chạy nền
                logger.warning(
                    'CV scoring failed; score column will be NULL',
                    cv_id=str(detail.cv.id),
                    error_type=type(score_err).__name__,
                )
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
                diagnostics=getattr(error, 'diagnostics', None),
            )
            try:
                failure = build_cv_processing_failure_report(step=step, error=error)
                report.update(stage='failed', error=failure)
                partial_timing: dict[str, Any] = {
                    'pipeline_started_at': pipeline_started_at,
                    'pipeline_finished_at': datetime.now(UTC).isoformat(),
                }
                if parse_ms is not None:
                    partial_timing['parse_ms'] = parse_ms
                if persist_ms is not None:
                    partial_timing['persist_ms'] = persist_ms
                report = apply_extraction_metrics(
                    report,
                    llm_calls=llm_calls,
                    model=llm_model,
                    timing=partial_timing,
                )
                result.cv_file.extraction_report = dict(report)
                await self._set_status(
                    result,
                    CvProcessingStatus.FAILED,
                    error_reason=_error_reason_from_report(report)
                    or user_facing_cv_processing_error(step=step, error=error),
                )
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
        *,
        error_reason: str | None | object = _UNSET,
        business_status: CvStatus | None = None,
    ) -> None:
        result.cv.processing_status = status
        result.cv_file.processing_status = status
        if error_reason is not _UNSET:
            result.cv.error_reason = error_reason  # type: ignore[assignment]
        if business_status is not None:
            result.cv.status = business_status
        updated = await self._cv_repo.update(result.cv)
        if updated is None:
            message = 'Uploaded CV no longer exists.'
            raise CvPersistenceError(message)
        result.cv = updated
        await self._update_file(result)
