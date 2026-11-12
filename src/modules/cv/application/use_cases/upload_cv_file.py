import io
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from uuid import UUID

from simple_result import Err, Ok, Result

from modules.cv.domain.constants import (
    ALLOWED_CV_EXTENSIONS,
    MANUAL_CV_S3_PREFIX,
    MAX_CV_FILE_SIZE_BYTES,
)
from modules.cv.domain.entities.candidate import Candidate
from modules.cv.domain.entities.cv import Cv
from modules.cv.domain.entities.cv_file import CvFile
from modules.cv.domain.enums import CvFileType, CvProcessingStatus, CvStatus
from modules.cv.domain.interfaces.candidate_repository import CandidateRepositoryABC
from modules.cv.domain.interfaces.cv_file_repository import CvFileRepositoryABC
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.email_cv.google_client import GmailOAuthError
from modules.email_cv.storage import S3CvStorage

_EXT_MAP: dict[str, CvFileType] = {
    ext: CvFileType[ext.lstrip('.').upper()] for ext in ALLOWED_CV_EXTENSIONS
}


def _validate_cv_bytes(content: bytes, suffix: str) -> None:
    if not content:
        raise GmailOAuthError('CV is empty or exceeds the file size limit.', 422)
    if suffix == '.pdf' and not content.startswith(b'%PDF-'):
        raise GmailOAuthError('Attachment is not a PDF file.', 422)
    if suffix == '.docx':
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as document:
                if not {'[Content_Types].xml', 'word/document.xml'} <= set(
                    document.namelist()
                ):
                    raise ValueError
        except (zipfile.BadZipFile, ValueError) as error:
            raise GmailOAuthError('Attachment is not a DOCX file.', 422) from error
    if suffix in {'.png', '.jpg', '.jpeg', '.webp'}:
        from PIL import Image

        try:
            with Image.open(io.BytesIO(content)) as image:
                expected = {
                    '.png': 'PNG',
                    '.jpg': 'JPEG',
                    '.jpeg': 'JPEG',
                    '.webp': 'WEBP',
                }[suffix]
                if image.format != expected:
                    raise ValueError('Image content does not match extension')
                image.verify()
        except (
            OSError,
            ValueError,
            SyntaxError,
            Image.DecompressionBombError,
        ) as error:
            raise GmailOAuthError('Attachment is not a valid CV image.', 422) from error


def _mime_type(suffix: str) -> str:
    if suffix == '.pdf':
        return 'application/pdf'
    if suffix in {'.png', '.jpg', '.jpeg', '.webp'}:
        return {
            '.png': 'image/png',
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.webp': 'image/webp',
        }[suffix]
    return 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'


@dataclass
class UploadCvFileCommand:
    original_filename: str
    file_content: bytes
    recruitment_session_id: UUID
    max_file_size_bytes: int = MAX_CV_FILE_SIZE_BYTES
    created_by: uuid.UUID | None = None


@dataclass
class UploadCvFileResult:
    candidate: Candidate
    cv: Cv
    cv_file: CvFile
    s3_key: str
    recruitment_session_id: UUID


class UploadCvFileHandler:
    def __init__(
        self,
        candidate_repository: CandidateRepositoryABC,
        cv_repository: CvRepositoryABC,
        cv_file_repository: CvFileRepositoryABC,
        storage: S3CvStorage,
    ) -> None:
        self._candidate_repo = candidate_repository
        self._cv_repo = cv_repository
        self._cv_file_repo = cv_file_repository
        self._storage = storage

    async def handle(
        self, command: UploadCvFileCommand
    ) -> Result[UploadCvFileResult, Exception]:
        original_name = command.original_filename
        suffix = Path(original_name).suffix.lower()
        stem = Path(original_name).stem

        file_type = _EXT_MAP.get(suffix)
        if file_type is None:
            return Err(
                ValueError(
                    f'Unsupported file type "{suffix}". Allowed: {", ".join(_EXT_MAP)}'
                )
            )

        file_size = len(command.file_content)
        if file_size > command.max_file_size_bytes:
            return Err(
                ValueError(
                    f'File size {file_size:,} bytes exceeds the '
                    f'{command.max_file_size_bytes // (1024 * 1024)} MB limit.'
                )
            )
        if len(original_name) > 500:
            return Err(GmailOAuthError('Attachment filename is too long.', 422))

        try:
            _validate_cv_bytes(command.file_content, suffix)
        except GmailOAuthError as error:
            return Err(error)

        file_id = uuid.uuid4()
        key = f'{MANUAL_CV_S3_PREFIX.strip("/")}/{file_id}{suffix}'.lstrip('/')
        mime = _mime_type(suffix)

        try:
            self._storage.configured()
            await self._storage.put(key, command.file_content, mime)
        except GmailOAuthError as error:
            return Err(error)

        candidate = (
            Candidate.Builder()
            .with_full_name(stem)
            .with_created_by(command.created_by)
            .build()
        )
        try:
            candidate = await self._candidate_repo.create(candidate)
        except Exception as exc:
            return Err(exc)

        cv = (
            Cv.Builder()
            .with_candidate_id(candidate.id)
            .with_recruitment_session_id(command.recruitment_session_id)
            .with_title(stem)
            .with_status(CvStatus.DRAFT)
            .with_created_by(command.created_by)
            .build()
        )
        try:
            cv = await self._cv_repo.create(cv)
        except Exception as exc:
            return Err(exc)

        stored_path = f's3://{self._storage.config.bucket}/{key}'
        cv_file = (
            CvFile.Builder()
            .with_id(file_id)
            .with_cv_id(cv.id)
            .with_file_name(PurePosixPath(original_name.replace('\\', '/')).name)
            .with_file_path(stored_path)
            .with_file_type(file_type)
            .with_file_size(file_size)
            .with_processing_status(CvProcessingStatus.PENDING)
            .with_is_primary(is_primary=True)
            .with_created_by(command.created_by)
            .build()
        )
        try:
            cv_file = await self._cv_file_repo.create(cv_file)
        except Exception as exc:
            return Err(exc)

        return Ok(
            UploadCvFileResult(
                candidate=candidate,
                cv=cv,
                cv_file=cv_file,
                s3_key=key,
                recruitment_session_id=command.recruitment_session_id,
            )
        )
