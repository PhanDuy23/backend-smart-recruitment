from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field

from core.config import settings
from modules.auth.presentation.dependencies import require_hr
from modules.cv.application.extraction_jobs import CvExtractionJobs
from modules.cv.application.use_cases.upload_cv_file import (
    UploadCvFileCommand,
    UploadCvFileHandler,
)
from modules.jobs.service import JdError
from modules.users.domain.entities import User
from shared.presentation.responses import data_response

router = APIRouter(prefix='/cvs', tags=['cv-extraction'], route_class=DishkaRoute)


class ConfirmOcrText(BaseModel):
    text: str = Field(min_length=1, max_length=100_000)


def enabled():
    if not settings.extraction.worker_enabled:
        raise HTTPException(503, 'Background CV extraction is disabled.')


async def run_job(call):
    try:
        return data_response(await call)
    except JdError as error:
        raise HTTPException(error.status, error.detail) from None


@router.post('/upload-async', status_code=202)
async def upload_async(
    file: UploadFile,
    actor: Annotated[User, Depends(require_hr)],
    upload: FromDishka[UploadCvFileHandler],
    jobs: FromDishka[CvExtractionJobs],
):
    enabled()
    content = await file.read(settings.upload.max_file_size_bytes + 1)
    result = await upload.handle(
        UploadCvFileCommand(
            original_filename=file.filename or 'upload',
            file_content=content,
            upload_dir=settings.upload.upload_dir,
            max_file_size_bytes=settings.upload.max_file_size_bytes,
            created_by=actor.id,
        )
    )
    if not result:
        error = result.unwrap_error()
        if isinstance(error, ValueError):
            if 'exceeds' in str(error):
                raise HTTPException(413, str(error))
            if 'Unsupported file type' in str(error):
                raise HTTPException(415, str(error))
            raise HTTPException(422, str(error))
        raise HTTPException(500, 'Could not store uploaded CV.')
    return await run_job(jobs.enqueue(actor, result.unwrap_value().cv_file.id))


@router.get('/files/{file_id}/extraction')
async def extraction_status(
    file_id: UUID,
    actor: Annotated[User, Depends(require_hr)],
    jobs: FromDishka[CvExtractionJobs],
):
    return await run_job(jobs.status(actor, file_id))


@router.post('/files/{file_id}/extract', status_code=202)
async def enqueue_extraction(
    file_id: UUID,
    actor: Annotated[User, Depends(require_hr)],
    jobs: FromDishka[CvExtractionJobs],
):
    enabled()
    return await run_job(jobs.enqueue(actor, file_id))


@router.post('/files/{file_id}/extraction/confirm', status_code=202)
async def confirm_extraction(
    file_id: UUID,
    body: ConfirmOcrText,
    actor: Annotated[User, Depends(require_hr)],
    jobs: FromDishka[CvExtractionJobs],
):
    enabled()
    return await run_job(jobs.enqueue(actor, file_id, body.text))
