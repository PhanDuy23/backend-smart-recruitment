from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter

from modules.cv.application.use_cases.list_cvs import ListCvsCommand, ListCvsHandler
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO
from modules.cv.presentation.dtos.cv_list_summary import CvListSummaryDTO
from modules.cv.presentation.dtos.list_cv_filter import ListCvsFilterRequestDTO
from modules.cv.presentation.endpoints import CV_FILTER, CV_PREFIX
from shared.presentation.responses import PaginatedResponse, paginated_response

router = APIRouter(
    prefix=CV_PREFIX,
    tags=['cvs'],
    route_class=DishkaRoute,
)


@router.post(CV_FILTER)
async def list_cvs_filter(
    body: ListCvsFilterRequestDTO,
    handler: FromDishka[ListCvsHandler],
) -> PaginatedResponse[CvListSummaryDTO | CvDetailDTO]:
    command = ListCvsCommand(
        filter=body,
    )
    result = await handler.handle(command)
    if not result:
        raise result.unwrap_error()

    payload = result.unwrap_value()
    return paginated_response(
        data=payload.items,
        total=payload.total,
        page=payload.page,
        page_size=payload.page_size,
        skip=payload.skip,
    )
