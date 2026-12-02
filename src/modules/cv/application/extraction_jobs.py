"""Durable extraction requests on cv_files, scoped to uploader/assigned HR."""

from datetime import UTC, datetime
from uuid import UUID

from sqlactive import DBConnection
from sqlalchemy import select

from modules.cv.domain.enums import CvProcessingStatus
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.cv.infrastructure.persistence.models.tables.cv_file import CvFileModel
from modules.email_cv.models import GmailCvImport
from modules.recruitment_sessions.models import RecruitmentSessionModel
from modules.recruitment_sessions.service import JdError
from modules.users.domain.enums import Role


class CvExtractionJobs:
    def __init__(self, conn: DBConnection):
        self.conn = conn

    async def context(self, db, actor, file_id: UUID, *, write: bool = False):
        query = select(CvFileModel).where(CvFileModel.id == file_id)
        if write:
            query = query.with_for_update()
        file = (await db.execute(query)).scalar_one_or_none()
        imported_probe = (
            (
                await db.execute(
                    select(GmailCvImport).where(GmailCvImport.cv_file_id == file_id)
                )
            )
            .scalar_one_or_none()
            if file is not None
            else None
        )
        is_manual = imported_probe is not None and imported_probe.mailbox == 'manual'
        allowed_roles = (
            (Role.HR, Role.HR_MANAGER, Role.HIRING_MANAGER)
            if is_manual
            else (Role.HR, Role.HR_MANAGER)
        )
        if file is None or actor.role not in allowed_roles:
            raise JdError(404, 'CV file not found.')
        cv = await db.get(CvModel, file.cv_id)
        if cv is None or cv.deleted_at is not None:
            raise JdError(404, 'CV file not found.')
        imported = imported_probe
        if is_manual:
            # Manual uploads were deliberately submitted by the uploader and
            # are accepted at intake; only the uploader (or an HR Manager)
            # may queue/requeue their extraction. The session does not need to
            # stay OPEN for the already-uploaded CV to be processed.
            if write and not (
                actor.id == file.created_by or actor.role == Role.HR_MANAGER
            ):
                raise JdError(
                    409,
                    'Chỉ người đã upload CV này hoặc HR Manager mới được chạy lại trích xuất.',
                )
        elif imported is not None:
            rec = (
                await db.get(RecruitmentSessionModel, imported.recruitment_session_id)
                if imported.recruitment_session_id
                else None
            )
            if rec is None or (
                actor.role == Role.HR and rec.assigned_hr_id != actor.id
            ):
                raise JdError(404, 'CV file not found.')
            if write and (
                imported.intake_status != 'ACCEPTED'
                or rec.status != 'OPEN'
                or actor.role != Role.HR
                or rec.assigned_hr_id != actor.id
            ):
                raise JdError(
                    409,
                    'Only the assigned HR can extract accepted CVs in an open session.',
                )
        elif actor.role == Role.HR and file.created_by != actor.id:
            raise JdError(404, 'CV file not found.')
        return file, cv, imported

    async def status(self, actor, file_id: UUID):
        async with self.conn.async_sessionmaker() as db:
            file, _, _ = await self.context(db, actor, file_id)
            return self.serialize(file)

    @staticmethod
    def serialize(file):
        report = file.extraction_report or {}
        return dict(
            cv_file_id=str(file.id),
            cv_id=str(file.cv_id),
            processing_status=file.processing_status.value,
            stage=report.get('stage'),
            needs_review=bool(report.get('needs_review')),
            extracted_text=file.extracted_text,
            report=report,
        )

    async def enqueue(self, actor, file_id: UUID, confirmed_text: str | None = None):
        async with self.conn.async_sessionmaker() as db, db.begin():
            file, cv, imported = await self.context(db, actor, file_id, write=True)
            report = dict(file.extraction_report or {})
            if file.processing_status == CvProcessingStatus.PROCESSING:
                raise JdError(409, 'CV extraction is already running.')
            if file.processing_status == CvProcessingStatus.COMPLETED:
                raise JdError(409, 'CV extraction is already completed.')
            if file.processing_status == CvProcessingStatus.PENDING and report.get(
                'job'
            ):
                if confirmed_text is not None and confirmed_text != report.get(
                    'confirmed_text'
                ):
                    raise JdError(409, 'A different text is already queued.')
                return self.serialize(file)
            # Serialize requests for multiple files belonging to the same CV.
            await db.execute(
                select(CvModel.id).where(CvModel.id == cv.id).with_for_update()
            )
            others = (
                await db.execute(
                    select(CvFileModel.id)
                    .where(
                        CvFileModel.cv_id == cv.id,
                        CvFileModel.id != file.id,
                        CvFileModel.processing_status.in_(
                            (CvProcessingStatus.PENDING, CvProcessingStatus.PROCESSING)
                        ),
                        CvFileModel.extraction_report['job']['requested_by']
                        .as_string()
                        .is_not(None),
                    )
                    .limit(1)
                )
            ).first()
            if others:
                raise JdError(409, 'Another file of this CV is queued or processing.')
            if confirmed_text is not None:
                if file.processing_status != CvProcessingStatus.REVIEW_REQUIRED:
                    raise JdError(409, 'This CV is not waiting for OCR text review.')
                from core.config import settings

                if (
                    not confirmed_text.strip()
                    or len(confirmed_text) > settings.extraction.max_text_chars
                ):
                    raise JdError(
                        422, 'Corrected text is empty or exceeds the extraction limit.'
                    )
                report.update(
                    confirmed_text=confirmed_text,
                    confirmed_by=str(actor.id),
                    confirmed_at=datetime.now(UTC).isoformat(),
                    needs_review=False,
                )
            elif file.processing_status == CvProcessingStatus.REVIEW_REQUIRED:
                raise JdError(
                    409, 'Submit corrected text through the confirmation endpoint.'
                )
            report.update(
                stage='queued',
                error=None,
                job={
                    'requested_by': str(actor.id),
                    'queued_at': datetime.now(UTC).isoformat(),
                },
            )
            file.extraction_report = report
            file.processing_status = cv.processing_status = CvProcessingStatus.PENDING
            return self.serialize(file)
