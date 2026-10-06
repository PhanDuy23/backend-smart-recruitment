import uuid

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, HTTPException, UploadFile, status

from core.config import settings
from modules.cv.application.use_cases.upload_cv_file import (
    UploadCvFileCommand,
    UploadCvFileHandler,
)
from modules.cv.domain.constants import (
    MAX_CV_FILE_SIZE_MB,
)
from modules.cv.domain.interfaces.candidate_repository import CandidateRepositoryABC
from modules.cv.domain.interfaces.cv_file_repository import CvFileRepositoryABC
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.cv.presentation.dtos import UploadCvFileResponseDTO
from modules.cv.presentation.endpoints import CV_PREFIX, CV_UPLOAD
from shared.presentation.responses import DataResponse, data_response

router = APIRouter(
    prefix=CV_PREFIX,
    tags=['cvs'],
    route_class=DishkaRoute,
)


@router.post(
    CV_UPLOAD,
    status_code=status.HTTP_201_CREATED,
    summary=f'Upload a CV file (PDF / DOC / DOCX, max {MAX_CV_FILE_SIZE_MB} MB)',
)
async def upload_cv_file(
    file: UploadFile,
    tenant_id: uuid.UUID,
    candidate_repo: FromDishka[CandidateRepositoryABC],
    cv_repo: FromDishka[CvRepositoryABC],
    cv_file_repo: FromDishka[CvFileRepositoryABC],
) -> DataResponse[UploadCvFileResponseDTO]:
    # Presentation chỉ đọc bytes và build command — không validate gì
    content = await file.read()

    command = UploadCvFileCommand(
        tenant_id=tenant_id,
        original_filename=file.filename or 'upload',
        file_content=content,
        upload_dir=settings.upload.upload_dir,
        # max_file_size_bytes lấy từ config nếu override, mặc định từ domain constant
        max_file_size_bytes=settings.upload.max_file_size_bytes,
    )
    handler = UploadCvFileHandler(
        candidate_repository=candidate_repo,
        cv_repository=cv_repo,
        cv_file_repository=cv_file_repo,
    )
    result = await handler.handle(command)

    if not result:
        exc = result.unwrap_error()
        msg = str(exc)
        if 'Unsupported file type' in msg:
            raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=msg)
        if 'exceeds' in msg:
            raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=msg)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=msg)

    return data_response(
        UploadCvFileResponseDTO.from_result(result.unwrap_value())
    )
