from typing import Annotated

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, status
from fastapi.security import HTTPAuthorizationCredentials

from core.config import settings
from modules.ai.extract.domain.exceptions import (
    ExtractionConfigError,
    ExtractionInputError,
    ExtractionOutputError,
    ExtractionTimeoutError,
    ExtractionUnavailableError,
)
from modules.auth.presentation.dependencies import bearer, get_current_user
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
from modules.users.domain.entities import User
from shared.presentation.responses import DataResponse, data_response

router = APIRouter(
    prefix=CV_PREFIX,
    tags=['cvs'],
    route_class=DishkaRoute,
)


async def optional_upload_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User | None:
    # Preserve legacy anonymous uploads; associate authenticated uploads with
    # their owner so the HR can view and confirm a later OCR review.
    if credentials is None:
        return None
    return await get_current_user(request, credentials)


@router.post(
    CV_UPLOAD,
    status_code=status.HTTP_201_CREATED,
    summary=f'Upload and extract a CV (PDF / DOCX / image, max {MAX_CV_FILE_SIZE_MB} MB; prefer upload-async for OCR)',
)
async def upload_cv_file(
    file: UploadFile,
    handler: FromDishka[UploadAndExtractCvHandler],
    actor: Annotated[User | None, Depends(optional_upload_user)],
) -> DataResponse[UploadCvFileResponseDTO]:
    # Presentation chỉ đọc bytes và build command — không validate gì
    content = await file.read()

    command = UploadCvFileCommand(
        original_filename=file.filename or 'upload',
        file_content=content,
        upload_dir=settings.upload.upload_dir,
        # max_file_size_bytes lấy từ config nếu override, mặc định từ domain constant
        max_file_size_bytes=settings.upload.max_file_size_bytes,
        created_by=actor.id if actor else None,
    )
    result = await handler.handle(command)

    if not result:
        exc = result.unwrap_error()
        msg = str(exc)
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
