from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from core.config import settings
from modules.auth.presentation.dependencies import require_hr
from modules.cv.application.extraction_jobs import CvExtractionJobs
from modules.cv.application.use_cases.upload_and_extract_cv import (
    UploadAndExtractCvHandler,
)
from modules.cv.presentation.api.upload import upload_cv_file
from modules.recruitment_sessions.service import JdError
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
    handler: FromDishka[UploadAndExtractCvHandler],
    background_tasks: BackgroundTasks,
    recruitment_session_id: UUID = Form(...),
):
    """Compatibility upload using master's session/S3/background lifecycle.

    Durable enqueue/confirmation below remains scoped to accepted CVs and the
    assigned HR; uploading does not bypass intake authorization.
    """
    enabled()
    response = await upload_cv_file(
        actor=actor,
        handler=handler,
        background_tasks=background_tasks,
        file=file,
        recruitment_session_id=recruitment_session_id,
    )
    uploaded = response.data
    return data_response(
        dict(
            cv_file_id=uploaded.cv_file.id,
            cv_id=uploaded.cv_id,
            recruitment_session_id=uploaded.recruitment_session_id,
            processing_status=uploaded.cv_file.processing_status,
            stage=uploaded.cv_file.extraction_stage,
            needs_review=uploaded.cv_file.needs_review,
            extracted_text=None,
            report={},
        )
    )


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
