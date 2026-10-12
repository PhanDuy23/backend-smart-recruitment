import uuid
from dataclasses import dataclass
from pathlib import Path

from simple_result import Err, Ok, Result

from modules.cv.domain.constants import ALLOWED_CV_EXTENSIONS, MAX_CV_FILE_SIZE_BYTES
from modules.cv.domain.entities.candidate import Candidate
from modules.cv.domain.entities.cv import Cv
from modules.cv.domain.entities.cv_file import CvFile
from modules.cv.domain.enums import CvFileType, CvProcessingStatus, CvStatus
from modules.cv.domain.interfaces.candidate_repository import CandidateRepositoryABC
from modules.cv.domain.interfaces.cv_file_repository import CvFileRepositoryABC
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC

# ── Allowed extensions ─────────────────────────────────────────────────────────
# Sourced from domain constants — single source of truth
_EXT_MAP: dict[str, CvFileType] = {
    ext: CvFileType[ext.lstrip('.').upper()]
    for ext in ALLOWED_CV_EXTENSIONS
}


@dataclass
class UploadCvFileCommand:
    tenant_id: uuid.UUID
    original_filename: str
    file_content: bytes
    upload_dir: str
    # max_file_size_bytes defaults to domain constant; can be overridden via config
    max_file_size_bytes: int = MAX_CV_FILE_SIZE_BYTES
    created_by: uuid.UUID | None = None


@dataclass
class UploadCvFileResult:
    """Candidate ở đây là placeholder tạm thời (tên file làm full_name, không có email/phone).

    Sau khi AI extract xong, UpsertCvDetailHandler sẽ lookup candidate thật
    theo email / phone. Nếu tìm thấy candidate khác, placeholder sẽ bị xóa
    và cv.candidate_id sẽ được reassign sang candidate thật.
    """
    candidate: Candidate
    cv: Cv
    cv_file: CvFile


class UploadCvFileHandler:
    def __init__(
        self,
        candidate_repository: CandidateRepositoryABC,
        cv_repository: CvRepositoryABC,
        cv_file_repository: CvFileRepositoryABC,
    ) -> None:
        self._candidate_repo = candidate_repository
        self._cv_repo = cv_repository
        self._cv_file_repo = cv_file_repository

    async def handle(
        self, command: UploadCvFileCommand
    ) -> Result[UploadCvFileResult, Exception]:
        original_name = command.original_filename
        suffix = Path(original_name).suffix.lower()
        stem = Path(original_name).stem

        # ── 1. Validate extension ──────────────────────────────────────────────
        file_type = _EXT_MAP.get(suffix)
        if file_type is None:
            return Err(
                ValueError(
                    f'Unsupported file type "{suffix}". '
                    f'Allowed: {", ".join(_EXT_MAP)}'
                )
            )

        # ── 2. Validate file size ──────────────────────────────────────────────
        file_size = len(command.file_content)
        if file_size > command.max_file_size_bytes:
            return Err(
                ValueError(
                    f'File size {file_size:,} bytes exceeds the '
                    f'{command.max_file_size_bytes // (1024 * 1024)} MB limit.'
                )
            )

        # ── 3. INSERT candidate placeholder ───────────────────────────────────
        # Dùng tên file làm full_name tạm. Email / phone chưa biết ở bước này —
        # sẽ được điền sau khi AI extract, và merge nếu trùng candidate đã có.
        candidate = (
            Candidate.Builder()
            .with_tenant_id(command.tenant_id)
            .with_full_name(stem)
            .with_created_by(command.created_by)
            .build()
        )
        try:
            candidate = await self._candidate_repo.create(candidate)
        except Exception as exc:
            return Err(exc)

        # ── 4. INSERT cv (title = tên file, candidate_id = placeholder) ────────
        cv = (
            Cv.Builder()
            .with_tenant_id(command.tenant_id)
            .with_candidate_id(candidate.id)
            .with_title(stem)
            .with_status(CvStatus.DRAFT)
            .with_created_by(command.created_by)
            .build()
        )
        try:
            cv = await self._cv_repo.create(cv)
        except Exception as exc:
            return Err(exc)

        # ── 5. Generate cv_file id trước → dùng làm tên file trên disk ────────
        file_id = uuid.uuid4()
        dest_dir = Path(command.upload_dir) / str(cv.id)
        dest_path = dest_dir / f'{file_id}{suffix}'

        # ── 6. Ghi bytes ra disk ───────────────────────────────────────────────
        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest_path.write_bytes(command.file_content)
        except OSError as exc:
            return Err(exc)

        # ── 7. INSERT cv_file (đã có cv.id và đường dẫn thực) ─────────────────
        cv_file = (
            CvFile.Builder()
            .with_id(file_id)
            .with_tenant_id(command.tenant_id)
            .with_cv_id(cv.id)
            .with_file_name(original_name)
            .with_file_path(str(dest_path))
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
            dest_path.unlink(missing_ok=True)
            return Err(exc)

        return Ok(UploadCvFileResult(candidate=candidate, cv=cv, cv_file=cv_file))
