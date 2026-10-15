import uuid

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, HTTPException, UploadFile, status

from core.config import settings
from modules.ai.extract.domain.exceptions import (
    ExtractionConfigError,
    ExtractionInputError,
    ExtractionOutputError,
    ExtractionTimeoutError,
    ExtractionUnavailableError,
)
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
from shared.presentation.responses import DataResponse, data_response

router = APIRouter(
    prefix=CV_PREFIX,
    tags=['cvs'],
    route_class=DishkaRoute,
)

# TODO: replace with actual tenant_id extracted from JWT token
_DEFAULT_TENANT_ID = uuid.UUID('9d8c7b6a-5f4e-3d2c-1b0a-987654321000')


@router.post(
    CV_UPLOAD,
    status_code=status.HTTP_201_CREATED,
    summary=f'Upload and extract a CV (PDF / DOCX, max {MAX_CV_FILE_SIZE_MB} MB)',
)
async def upload_cv_file(
    file: UploadFile,
    tenant_id: uuid.UUID,
    handler: FromDishka[UploadAndExtractCvHandler],
) -> DataResponse[UploadCvFileResponseDTO]:
    # Presentation chỉ đọc bytes và build command — không validate gì
    content = await file.read()

    # TODO: extract tenant_id from JWT token (e.g. request.state.user.tenant_id)
    tenant_id = _DEFAULT_TENANT_ID

    command = UploadCvFileCommand(
        tenant_id=tenant_id,
        original_filename=file.filename or 'upload',
        file_content=content,
        upload_dir=settings.upload.upload_dir,
        # max_file_size_bytes lấy từ config nếu override, mặc định từ domain constant
        max_file_size_bytes=settings.upload.max_file_size_bytes,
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

    return data_response(
        UploadCvFileResponseDTO.from_result(result.unwrap_value())
    )
