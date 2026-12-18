"""HR Manager analytics from persisted creation dates and current CV state."""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlactive import DBConnection
from sqlalchemy import func, select, text

from modules.auth.presentation.dependencies import get_current_user
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.dashboard.overview import overview_page
from modules.dashboard.reports import hr_kpi_report
from modules.dashboard.workload import workload_counts
from modules.offers.models import OfferModel
from modules.users.domain.entities import User
from modules.users.domain.enums import Role
from shared.presentation.responses import DataResponse, data_response

router = APIRouter(
    prefix='/dashboard/hr-manager', tags=['dashboard'], route_class=DishkaRoute
)


async def require_hr_manager(user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role != Role.HR_MANAGER:
        raise HTTPException(403, 'HR Manager required')
    return user


def period_start(period: str, now: datetime) -> datetime:
    local = now.astimezone(ZoneInfo('Asia/Ho_Chi_Minh'))
    start = local.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == 'week':
        start -= timedelta(days=start.weekday())
    elif period == 'month':
        start = start.replace(day=1)
    else:
        start = start.replace(month=1, day=1)
    return start.astimezone(UTC)


@router.get('/analytics')
async def analytics(
    _actor: Annotated[User, Depends(require_hr_manager)],
    conn: FromDishka[DBConnection],
    period: Literal['week', 'month', 'year'] = 'month',
) -> DataResponse:
    now = datetime.now(UTC)
    start = period_start(period, now)
    unit = 'month' if period == 'year' else 'day'
    cv_bucket = func.date_trunc(
        unit,
        func.timezone('Asia/Ho_Chi_Minh', func.timezone('UTC', CvModel.created_at)),
    )
    offer_bucket = func.date_trunc(
        unit, func.timezone('Asia/Ho_Chi_Minh', OfferModel.created_at)
    )
    async with conn.async_sessionmaker() as db:
        activity = (
            await db.execute(
                select(cv_bucket, func.count(CvModel.id))
                .where(
                    CvModel.deleted_at.is_(None),
                    CvModel.created_at >= start.replace(tzinfo=None),
                    CvModel.created_at <= now.replace(tzinfo=None),
                )
                .group_by(cv_bucket)
                .order_by(cv_bucket)
            )
        ).all()
        offers = (
            await db.execute(
                select(offer_bucket, func.count(OfferModel.id))
                .join(CvModel, CvModel.id == OfferModel.cv_id)
                .where(
                    CvModel.deleted_at.is_(None),
                    OfferModel.created_at >= start,
                    OfferModel.created_at <= now,
                )
                .group_by(offer_bucket)
                .order_by(offer_bucket)
            )
        ).all()
        states = (
            await db.execute(
                select(CvModel.status, func.count(CvModel.id))
                .where(CvModel.deleted_at.is_(None))
                .group_by(CvModel.status)
            )
        ).all()
    return data_response(
        {
            'generated_at': now,
            'period': period,
            'start': start,
            'timezone': 'Asia/Ho_Chi_Minh',
            'bucket': unit,
            'activity': [
                {'date': date.isoformat(), 'count': count} for date, count in activity
            ],
            'offers': [
                {'date': date.isoformat(), 'count': count} for date, count in offers
            ],
            'states': [
                {'status': str(status), 'count': count} for status, count in states
            ],
        }
    )


@router.get('/workload')
async def workload(
    _actor: Annotated[User, Depends(require_hr_manager)],
    conn: FromDishka[DBConnection],
) -> DataResponse:
    return data_response({'tasks': await workload_counts(conn, datetime.now(UTC))})


@router.get('/kpi-report')
async def kpi_report(
    _actor: Annotated[User, Depends(require_hr_manager)],
    conn: FromDishka[DBConnection],
    month: Annotated[str | None, Query(description='Tháng cần thống kê (YYYY-MM)')] = None,
    hr_id: Annotated[UUID | None, Query(description='Lọc theo HR phụ trách')] = None,
) -> DataResponse:
    try:
        payload = await hr_kpi_report(conn, month=month, hr_id=hr_id)
    except ValueError as error:
        raise HTTPException(422, detail=str(error)) from None
    return data_response(payload)


@router.get('/overview')
async def overview(
    _actor: Annotated[User, Depends(require_hr_manager)],
    conn: FromDishka[DBConnection],
    period: Literal['week', 'month', 'year', 'all'] = 'month',
    group: Literal['all', 'expiring', 'completed', 'missed', 'pending_jds'] = 'all',
    page: Annotated[int, Query(ge=1)] = 1,
) -> DataResponse:
    async with conn.async_sessionmaker() as db:
        await db.execute(
            text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        )
        now = (await db.execute(select(func.transaction_timestamp()))).scalar_one()
        start = end = None
        if period != 'all':
            start = period_start(period, now)
            # A full calendar period includes upcoming deadlines within that period.
            offset = {'week': 7, 'month': 32, 'year': 366}[period]
            end = period_start(period, start + timedelta(days=offset))
        return data_response(await overview_page(db, now, start, end, group, page))
