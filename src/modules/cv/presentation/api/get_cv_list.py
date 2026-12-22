from typing import Annotated

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, HTTPException

from modules.auth.presentation.dependencies import require_interview_participant
from modules.cv.application.exceptions import JdCvSimilaritySortError
from modules.cv.application.use_cases.list_cvs import ListCvsCommand, ListCvsHandler
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO
from modules.cv.presentation.dtos.cv_list_summary import CvListSummaryDTO
from modules.cv.presentation.dtos.list_cv_filter import ListCvsFilterRequestDTO
from modules.cv.presentation.endpoints import CV_FILTER, CV_PREFIX
from modules.users.domain.entities import Role, User
from shared.presentation.responses import PaginatedResponse, paginated_response

router = APIRouter(
    prefix=CV_PREFIX,
    tags=['cvs'],
    route_class=DishkaRoute,
)


@router.post(CV_FILTER)
async def list_cvs_filter(
    actor: Annotated[User, Depends(require_interview_participant)],
    body: ListCvsFilterRequestDTO,
    handler: FromDishka[ListCvsHandler],
) -> PaginatedResponse[CvListSummaryDTO | CvDetailDTO]:
    command = ListCvsCommand(
        filter=body,
        assigned_hr_id=actor.id if actor.role == Role.HR else None,
    )
    result = await handler.handle(command)
    if not result:
        exc = result.unwrap_error()
        if isinstance(exc, JdCvSimilaritySortError):
            raise HTTPException(exc.status_code, detail=str(exc)) from None
        raise exc

    payload = result.unwrap_value()
    return paginated_response(
        data=payload.items,
        total=payload.total,
        page=payload.page,
        page_size=payload.page_size,
        skip=payload.skip,
    )
