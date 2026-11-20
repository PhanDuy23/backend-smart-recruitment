from typing import Annotated, Literal
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, Query, Response

from modules.auth.presentation.dependencies import require_hr_manager
from modules.dashboard.insights import DashboardInsights, InsightRequest
from modules.dashboard.service import HrManagerDashboardService
from modules.users.domain.entities import User

router = APIRouter(
    prefix='/hr-manager/dashboard',
    tags=['hr-manager-dashboard'],
    route_class=DishkaRoute,
)
Manager = Annotated[User, Depends(require_hr_manager)]
Page = Annotated[int, Query(ge=1)]
PageSize = Annotated[int, Query(ge=1, le=100)]
UpcomingDays = Annotated[int, Query(ge=1, le=30)]
ScreeningHours = Annotated[int, Query(ge=1, le=720)]
AlertKind = Literal[
    'sla_overdue',
    'sla_due_soon',
    'intake_deadline_passed',
    'intake_deadline_soon',
    'unassigned',
    'hr_unavailable',
    'screening_backlog',
]


def respond(response: Response, data: dict[str, object]) -> dict[str, object]:
    response.headers['Cache-Control'] = 'no-store'
    return {'success': True, 'data': data}


@router.post('/insights')
async def insights(
    _actor: Manager,
    response: Response,
    request: InsightRequest,
    service: FromDishka[DashboardInsights],
) -> dict[str, object]:
    return respond(response, await service.explain(request))


@router.get('/overview')
async def overview(
    _actor: Manager,
    response: Response,
    service: FromDishka[HrManagerDashboardService],
    upcoming_days: UpcomingDays = 3,
    screening_age_hours: ScreeningHours = 48,
) -> dict[str, object]:
    return respond(response, await service.overview(upcoming_days, screening_age_hours))


@router.get('/workload')
async def workload(
    _actor: Manager,
    response: Response,
    service: FromDishka[HrManagerDashboardService],
    page: Page = 1,
    page_size: PageSize = 20,
    screening_age_hours: ScreeningHours = 48,
) -> dict[str, object]:
    return respond(
        response, await service.workload(page, page_size, screening_age_hours)
    )


@router.get('/pending-cvs')
async def pending_cvs(
    _actor: Manager,
    response: Response,
    service: FromDishka[HrManagerDashboardService],
    page: Page = 1,
    page_size: PageSize = 20,
    screening_age_hours: ScreeningHours = 48,
    session_id: UUID | None = None,
    hr_id: UUID | None = None,
    aged_only: bool = False,
) -> dict[str, object]:
    return respond(
        response,
        await service.pending_cvs(
            page, page_size, screening_age_hours, session_id, hr_id, aged_only
        ),
    )


@router.get('/alerts')
async def alerts(
    _actor: Manager,
    response: Response,
    service: FromDishka[HrManagerDashboardService],
    page: Page = 1,
    page_size: PageSize = 20,
    upcoming_days: UpcomingDays = 3,
    screening_age_hours: ScreeningHours = 48,
    kind: AlertKind | None = None,
) -> dict[str, object]:
    return respond(
        response,
        await service.alerts(page, page_size, upcoming_days, screening_age_hours, kind),
    )
