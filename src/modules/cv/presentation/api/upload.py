import uuid

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Form, HTTPException, Query, UploadFile, status

from core.config import settings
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


@router.post(
    CV_UPLOAD,
    status_code=status.HTTP_201_CREATED,
    summary=f'Upload and extract a CV (PDF / DOCX, max {MAX_CV_FILE_SIZE_MB} MB)',
)
async def upload_cv_file(
    file: UploadFile,
    handler: FromDishka[UploadAndExtractCvHandler],
    tenant_id: uuid.UUID | None = Query(default=None),
) -> DataResponse[UploadCvFileResponseDTO]:
    effective_tenant_id = tenant_id or uuid.UUID('00000000-0000-0000-0000-000000000000')
    # Presentation chỉ đọc bytes và build command — không validate gì
    content = await file.read()

    command = UploadCvFileCommand(
        tenant_id=effective_tenant_id,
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


@router.get(
    '',
    summary='Get list of CVs',
)
async def list_cvs() -> DataResponse[list[dict]]:
    from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
    from modules.cv.infrastructure.persistence.models.tables.skill import CvSkillModel, SkillModel
    from modules.cv.infrastructure.persistence.models.tables.cv_level import CvLevelModel
    from sqlalchemy.orm import selectinload

    query = (
        CvModel.select()
        .options(
            selectinload(CvModel.candidate),
            selectinload(CvModel.cv_skills).joinedload(CvSkillModel.skill),
        )
        .order_by(CvModel.created_at.desc())
    )
    cv_records = await query.all()

    result_list = []
    for cv in cv_records:
        candidate_name = cv.candidate.full_name if cv.candidate else 'Unknown'
        skills = [cs.skill.name for cs in cv.cv_skills if cs.skill]
        result_list.append({
            'id': str(cv.id),
            'candidate_id': str(cv.candidate_id),
            'candidate_name': candidate_name,
            'role_title': cv.title,
            'level': None,
            'years_of_experience': float(cv.total_years_of_experience) if cv.total_years_of_experience else None,
            'skills': skills,
            'status': cv.status.value if hasattr(cv.status, 'value') else str(cv.status),
            'processing_status': cv.processing_status.value if hasattr(cv.processing_status, 'value') else str(cv.processing_status),
            'created_at': cv.created_at.timestamp() if cv.created_at else None,
            'updated_at': cv.updated_at.timestamp() if cv.updated_at else None,
        })

    return data_response(result_list)

