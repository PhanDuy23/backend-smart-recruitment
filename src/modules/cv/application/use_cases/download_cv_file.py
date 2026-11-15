from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from simple_result import Err, Ok, Result

from modules.cv.application.exceptions import CvAttachmentNotFoundError, CvNotFoundError
from modules.cv.domain.entities.cv_file import CvFile
from modules.cv.domain.enums import CvFileType
from modules.cv.domain.interfaces.cv_file_repository import CvFileRepositoryABC
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.email_cv.google_client import GmailOAuthError
from modules.email_cv.storage import S3CvStorage


def _pick_primary_file(files: list[CvFile]) -> CvFile | None:
    if not files:
        return None
    return next((f for f in files if f.is_primary), files[0])


def _media_type(file_name: str, file_type: CvFileType) -> str:
    name = file_name.lower()
    if file_type == CvFileType.PDF or name.endswith('.pdf'):
        return 'application/pdf'
    if file_type in (CvFileType.DOCX, CvFileType.DOC) or name.endswith(('.docx', '.doc')):
        return 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    if file_type in (CvFileType.PNG, CvFileType.JPG, CvFileType.JPEG, CvFileType.WEBP):
        return f'image/{file_type.value}'
    if file_type == CvFileType.TXT or name.endswith('.txt'):
        return 'text/plain; charset=utf-8'
    return 'application/octet-stream'


@dataclass(frozen=True)
class CvFileDownload:
    content: bytes
    file_name: str
    media_type: str


class DownloadCvFileHandler:
    def __init__(
        self,
        cv_repo: CvRepositoryABC,
        cv_file_repo: CvFileRepositoryABC,
        storage: S3CvStorage,
    ) -> None:
        self._cv_repo = cv_repo
        self._cv_file_repo = cv_file_repo
        self._storage = storage

    async def handle(self, cv_id: UUID) -> Result[CvFileDownload, Exception]:
        cv = await self._cv_repo.get_by_id(cv_id)
        if cv is None or cv.is_deleted:
            return Err(CvNotFoundError(cv_id))

        files = await self._cv_file_repo.all_by_cv(cv_id)
        chosen = _pick_primary_file(files)
        if chosen is None:
            return Err(CvAttachmentNotFoundError(cv_id))

        try:
            content = await self._storage.read(chosen.file_path)
        except GmailOAuthError as error:
            if error.status == 404:
                return Err(
                    CvAttachmentNotFoundError(
                        cv_id,
                        detail=error.detail,
                    )
                )
            return Err(error)

        return Ok(
            CvFileDownload(
                content=content,
                file_name=chosen.file_name,
                media_type=_media_type(
                    chosen.file_name,
                    chosen.file_type
                    if isinstance(chosen.file_type, CvFileType)
                    else CvFileType(chosen.file_type),
                ),
            )
        )