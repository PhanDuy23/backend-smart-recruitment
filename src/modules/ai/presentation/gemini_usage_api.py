from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, Query

from modules.ai.usage.dtos import CvFileGeminiUsageDTO, CvGeminiUsageSummaryDTO
from modules.ai.usage.service import GeminiUsageService
from modules.auth.presentation.dependencies import require_hr
from modules.cv.presentation.api.extraction import run_job
from modules.users.domain.entities import User
from shared.presentation.responses import DataResponse, data_response

router = APIRouter(
    prefix='/ai/gemini-usage',
    tags=['ai-gemini-usage'],
    route_class=DishkaRoute,
)

HrUser = Annotated[User, Depends(require_hr)]


@router.get('/cv-files/{cv_file_id}')
async def cv_file_gemini_usage(
    cv_file_id: UUID,
    actor: HrUser,
    service: FromDishka[GeminiUsageService],
) -> DataResponse[CvFileGeminiUsageDTO]:
    return await run_job(service.cv_file_usage(actor, cv_file_id))


@router.get('/summary')
async def cv_gemini_usage_summary(
    actor: HrUser,
    service: FromDishka[GeminiUsageService],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DataResponse[CvGeminiUsageSummaryDTO]:
    return await run_job(service.cv_summary(actor, page=page, page_size=page_size))