"""Single bounded extraction consumer; queue survives API/process restart."""

import asyncio
import tempfile
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
from uuid import UUID, uuid4

from sqlalchemy import select, text

from core.config import settings
from core.logger import get_app_logger
from modules.cv.application.extraction_jobs import CvExtractionJobs
from modules.cv.application.use_cases.upload_and_extract_cv import (
    UploadAndExtractCvHandler,
)
from modules.cv.application.use_cases.upload_cv_file import UploadCvFileResult
from modules.cv.domain.constants import MANUAL_CV_S3_PREFIX
from modules.cv.domain.enums import CvProcessingStatus as Status
from modules.cv.infrastructure.persistence.models.tables.candidate import CandidateModel
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.cv.infrastructure.persistence.models.tables.cv_file import CvFileModel
from modules.email_cv.models import GmailCvImport
from modules.email_cv.storage import S3CvStorage
from modules.notifications.events import notify_extraction
from modules.users.infrastructure.persistence.models.orm import UserModel

logger = get_app_logger('cv.extraction_worker')


class CvExtractionWorker:
    def __init__(self, jobs: CvExtractionJobs, processor: UploadAndExtractCvHandler):
        self.jobs, self.processor = jobs, processor
        self.conn = jobs.conn
        self.storage = S3CvStorage(settings.s3)
        self.lock = asyncio.Lock()

    async def run(self):
        while settings.extraction.worker_enabled:
            task = asyncio.create_task(self.tick())
            try:
                # Do not release the DB advisory lock/temporary files while an
                # OCR thread is still running during graceful shutdown.
                await asyncio.shield(task)
            except asyncio.CancelledError:
                try:
                    await task
                except Exception as error:
                    logger.error(
                        'CV extraction stopped after job failure',
                        error_type=type(error).__name__,
                    )
                raise
            except Exception as error:
                logger.error(
                    'CV extraction worker failed', error_type=type(error).__name__
                )
            await asyncio.sleep(settings.extraction.worker_interval_seconds)

    @asynccontextmanager
    async def exclusive(self):
        if self.lock.locked():
            yield False
            return
        async with self.lock:
            engine = self.conn.async_engine
            if engine.dialect.name != 'postgresql':
                yield True
                return
            async with engine.begin() as guard:
                acquired = (
                    await guard.execute(
                        text('SELECT pg_try_advisory_xact_lock(7182643930231232)')
                    )
                ).scalar_one()
                yield acquired

    async def fail(self, file_id, message):
        async with self.conn.async_sessionmaker() as db, db.begin():
            file = await db.get(CvFileModel, file_id)
            if file is None:
                return
            report = dict(file.extraction_report or {})
            previous_status = file.processing_status
            report.update(stage='failed', error={'message': message})
            file.extraction_report = report
            file.processing_status = Status.FAILED
            cv = await db.get(CvModel, file.cv_id)
            if cv:
                cv.processing_status = Status.FAILED
                cv.error_reason = message
            await notify_extraction(db, file, previous_status)

    async def _cleanup_stale_files(self) -> None:
        """Fail runs that no consumer can finish.

        A previous consumer holding this lock cannot still be processing;
        interrupted jobs fail visibly — never silently repeat Gemini calls.
        Timestamps columns are naive (server time); compare in naive UTC.
        """
        stale_before = (
            datetime.now(UTC).replace(tzinfo=None)
            - timedelta(minutes=settings.extraction.stale_processing_minutes)
        )
        async with self.conn.async_sessionmaker() as db:
            interrupted = (
                (
                    await db.execute(
                        select(CvFileModel.id).where(
                            CvFileModel.processing_status == Status.PROCESSING,
                            CvFileModel.extraction_report['job']['requested_by']
                            .as_string()
                            .is_not(None),
                            # Only worker-claimed runs carry claim_id; runs
                            # started by the in-process background fallback
                            # must not be failed while still alive.
                            CvFileModel.extraction_report['claim_id']
                            .as_string()
                            .is_not(None),
                        )
                    )
                )
                .scalars()
                .all()
            )
            orphaned_background = (
                (
                    await db.execute(
                        select(CvFileModel.id).where(
                            CvFileModel.processing_status == Status.PROCESSING,
                            CvFileModel.extraction_report['job']['requested_by']
                            .as_string()
                            .is_not(None),
                            CvFileModel.extraction_report['claim_id']
                            .as_string()
                            .is_(None),
                            CvFileModel.updated_at < stale_before,
                        )
                    )
                )
                .scalars()
                .all()
            )
            stale_manual_uploads = (
                (
                    await db.execute(
                        select(CvFileModel.id)
                        .join(
                            GmailCvImport,
                            GmailCvImport.cv_file_id == CvFileModel.id,
                        )
                        .where(
                            CvFileModel.processing_status == Status.PENDING,
                            GmailCvImport.mailbox == 'manual',
                            CvFileModel.extraction_report['job']['requested_by']
                            .as_string()
                            .is_(None),
                            CvFileModel.created_at < stale_before,
                        )
                    )
                )
                .scalars()
                .all()
            )
        for identity in interrupted:
            await self.fail(
                identity,
                'Extraction was interrupted. Review the status and request a retry.',
            )
        for identity in orphaned_background:
            await self.fail(
                identity,
                'Background extraction stopped responding. '
                'Review the status and request a retry.',
            )
        for identity in stale_manual_uploads:
            await self.fail(
                identity,
                'Uploaded CV was never processed. Please upload it again.',
            )

    async def tick(self):
        async with self.exclusive() as acquired:
            if not acquired:
                return
            await self._cleanup_stale_files()
            async with self.conn.async_sessionmaker() as db, db.begin():
                file = (
                    await db.execute(
                        select(CvFileModel)
                        .where(
                            CvFileModel.processing_status == Status.PENDING,
                            CvFileModel.extraction_report['job']['requested_by']
                            .as_string()
                            .is_not(None),
                        )
                        .order_by(CvFileModel.created_at, CvFileModel.id)
                        .limit(1)
                        .with_for_update(skip_locked=True)
                    )
                ).scalar_one_or_none()
                if file is None:
                    return
                identity = file.id
                report = dict(file.extraction_report)
                report.update(
                    stage='processing',
                    claim_id=str(uuid4()),
                    started_at=datetime.now(UTC).isoformat(),
                )
                file.extraction_report = report
                file.processing_status = Status.PROCESSING
                claim_id = report['claim_id']
                actor_id = UUID(report['job']['requested_by'])
            try:

                async def authorize():
                    async with self.conn.async_sessionmaker() as db:
                        actor = await db.get(UserModel, actor_id)
                        if (
                            actor is None
                            or not actor.is_active
                            or actor.deleted_at is not None
                        ):
                            raise ValueError('Requesting user is no longer active')
                        file, cv, imported = await self.jobs.context(
                            db, actor, identity, write=True
                        )
                        if (file.extraction_report or {}).get('claim_id') != claim_id:
                            raise ValueError('Extraction request was replaced')
                        candidate = await db.get(CandidateModel, cv.candidate_id)
                        if candidate is None:
                            raise ValueError('Candidate no longer exists')
                        return UploadCvFileResult(
                            candidate.to_entity(),
                            cv.to_entity(),
                            file.to_entity(),
                            imported.s3_key
                            if imported is not None
                            else urlparse(file.file_path).path.lstrip('/'),
                            cv.recruitment_session_id,
                        ), imported

                result, imported = await authorize()
                reuse_candidate_cv = imported is None or imported.mailbox == 'manual'
                confirmed = (result.cv_file.extraction_report or {}).get(
                    'confirmed_text'
                )
                if confirmed is not None:
                    await self.processor.process(
                        result,
                        updated_by=actor_id,
                        confirmed_text=confirmed,
                        reuse_candidate_cv=reuse_candidate_cv,
                        authorize=authorize,
                    )
                else:
                    async with self.local_source(result.cv_file, imported) as path:
                        await self.processor.process(
                            result,
                            updated_by=actor_id,
                            parse_path=path,
                            reuse_candidate_cv=reuse_candidate_cv,
                            authorize=authorize,
                        )
            except Exception as error:
                logger.error(
                    'CV extraction job failed',
                    cv_file_id=str(identity),
                    error_type=type(error).__name__,
                )
                await self.fail(
                    identity,
                    'Could not process this file. Check permissions/storage/configuration before retrying.',
                )

    @asynccontextmanager
    async def local_source(self, file, imported):
        source = urlparse(file.file_path)
        if source.scheme == 's3':
            key = source.path.lstrip('/')
            prefix = (
                MANUAL_CV_S3_PREFIX
                if imported is not None and imported.mailbox == 'manual'
                else self.storage.config.prefix
            ).strip('/')
            if (
                source.netloc != self.storage.config.bucket
                or (prefix and not key.startswith(prefix + '/'))
                or imported is None
                or imported.s3_key != key
            ):
                raise ValueError('S3 source does not match the imported file')
            content = await self.storage.read(key)
            with tempfile.TemporaryDirectory(prefix='cv-extract-') as root:
                path = Path(root) / ('source' + Path(file.file_name).suffix.lower())
                await asyncio.to_thread(path.write_bytes, content)
                yield path
        else:
            path = Path(file.file_path).resolve()
            path.relative_to(Path(settings.upload.upload_dir).resolve())
            if not path.is_file():
                raise FileNotFoundError('Uploaded CV source is missing')
            yield path
