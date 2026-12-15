from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends

from modules.auth.presentation.dependencies import require_interview_participant
from modules.cv.application.use_cases.get_cv_detail import GetCvDetailHandler
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO
from modules.cv.presentation.endpoints import CV_DETAIL, CV_PREFIX
from modules.users.domain.entities import User
from shared.presentation.responses import DataResponse, data_response

router = APIRouter(
    prefix=CV_PREFIX,
    tags=['cvs'],
    route_class=DishkaRoute,
)


@router.get(CV_DETAIL)
async def get_cv_detail(
    id_: UUID,
    _: Annotated[User, Depends(require_interview_participant)],
    handler: FromDishka[GetCvDetailHandler],
) -> DataResponse[CvDetailDTO]:
    result = await handler.handle(id_)
    if not result:
        raise result.unwrap_error()
    return data_response(result.unwrap_value())