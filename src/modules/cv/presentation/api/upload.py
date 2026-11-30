from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    Form,
    HTTPException,
    UploadFile,
    status,
)

from core.config import settings
from modules.ai.extract.domain.exceptions import (
    ExtractionConfigError,
    ExtractionInputError,
    ExtractionOutputError,
    ExtractionTimeoutError,
    ExtractionUnavailableError,
)
from modules.auth.presentation.dependencies import require_session_viewer
from modules.cv.application.use_cases.upload_and_extract_cv import (
    CvExtractionError,
    CvPersistenceError,
    UploadAndExtractCvHandler,
)
from modules.cv.application.use_cases.upload_cv_file import (
    UploadCvFileCommand,
)
from modules.cv.domain.constants import (
    MAX_CV_FILE_SIZE_MB,
)
from modules.cv.presentation.dtos import UploadCvFileResponseDTO
from modules.cv.presentation.endpoints import CV_PREFIX, CV_UPLOAD
from modules.email_cv.google_client import GmailOAuthError
from modules.recruitment_sessions.manual_upload_session import ManualUploadSessionError
from modules.users.domain.entities import User
from shared.presentation.responses import DataResponse, data_response

router = APIRouter(
    prefix=CV_PREFIX,
    tags=['cvs'],
    route_class=DishkaRoute,
)


@router.post(
    CV_UPLOAD,
    status_code=status.HTTP_201_CREATED,
    summary=f'Upload and extract a CV (PDF / DOCX / image, max {MAX_CV_FILE_SIZE_MB} MB)',
)
async def upload_cv_file(
    actor: Annotated[User, Depends(require_session_viewer)],
    handler: FromDishka[UploadAndExtractCvHandler],
    background_tasks: BackgroundTasks,
    file: UploadFile,
    recruitment_session_id: UUID = Form(...),
) -> DataResponse[UploadCvFileResponseDTO]:
    content = await file.read()

    command = UploadCvFileCommand(
        original_filename=file.filename or 'upload',
        file_content=content,
        recruitment_session_id=recruitment_session_id,
        max_file_size_bytes=settings.upload.max_file_size_bytes,
        created_by=actor.id,
    )
    result = await handler.handle(command, background_tasks=background_tasks)

    if not result:
        exc = result.unwrap_error()
        msg = str(exc)
        if isinstance(exc, ManualUploadSessionError):
            raise HTTPException(exc.status_code, detail=msg)
        if isinstance(exc, GmailOAuthError):
            raise HTTPException(exc.status, detail=exc.detail)
        if isinstance(exc, ExtractionTimeoutError):
            raise HTTPException(status.HTTP_504_GATEWAY_TIMEOUT, detail=msg)
        if isinstance(exc, (ExtractionConfigError, ExtractionUnavailableError)):
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=msg)
        if isinstance(exc, ExtractionOutputError):
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=msg)
        if isinstance(exc, ExtractionInputError):
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, detail=msg)
        if isinstance(exc, CvExtractionError):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=msg)
        if isinstance(exc, CvPersistenceError):
            raise HTTPException(
                status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail='Could not save extracted CV information.',
            )
        if 'Unsupported file type' in msg:
            raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=msg)
        if 'exceeds' in msg:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, detail=msg)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=msg)

    return data_response(UploadCvFileResponseDTO.from_result(result.unwrap_value()))
