from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Query

from modules.cv.application.services.extraction_accuracy import (
    DEFAULT_MONTHS_TOLERANCE,
)
from modules.cv.application.use_cases.get_extraction_accuracy import (
    GetExtractionAccuracyHandler,
    ListExtractionAccuracyHandler,
)
from modules.cv.presentation.endpoints import CV_PREFIX
from shared.presentation.responses import data_response

router = APIRouter(
    prefix=CV_PREFIX,
    tags=['cv-extraction-accuracy'],
    route_class=DishkaRoute,
)


@router.get('/extraction-accuracy')
async def list_extraction_accuracy(
    recruitment_session_id: Annotated[UUID, Query()],
    handler: FromDishka[ListExtractionAccuracyHandler],
    months_tolerance: Annotated[int, Query(ge=0, le=12)] = DEFAULT_MONTHS_TOLERANCE,
):
    result = await handler.handle(
        recruitment_session_id, months_tolerance=months_tolerance
    )
    if not result:
        raise result.unwrap_error()
    return data_response(result.unwrap_value())


@router.get('/{id_}/extraction-accuracy')
async def get_extraction_accuracy(
    id_: UUID,
    handler: FromDishka[GetExtractionAccuracyHandler],
    months_tolerance: Annotated[int, Query(ge=0, le=12)] = DEFAULT_MONTHS_TOLERANCE,
):
    result = await handler.handle(id_, months_tolerance=months_tolerance)
    if not result:
        raise result.unwrap_error()
    return data_response(result.unwrap_value())