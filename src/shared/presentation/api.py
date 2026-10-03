from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter
from sqlactive import DBConnection
from sqlalchemy import text

from core.health import server_health
from shared.presentation.dtos import DBHealthStatus, ServerHealthResponse
from shared.presentation.responses import DataResponse, data_response

router = APIRouter(
    prefix='/health',
    tags=['health'],
    route_class=DishkaRoute,
)


@router.get('/')
async def read_health(
    db: FromDishka[DBConnection],
) -> DataResponse[ServerHealthResponse]:
    db_ok = False
    db_message = 'unreachable'
    try:
        async with db.async_sessionmaker() as session:
            await session.execute(text('SELECT 1'))
        db_ok = True
        db_message = 'ok'
    except Exception as exc:  # noqa: BLE001
        db_message = str(exc)

    return data_response(
        ServerHealthResponse(
            message='ok' if server_health.is_healthy else server_health.get_unhealthy_reason(),
            healthy=server_health.is_healthy and db_ok,
            db=DBHealthStatus(connected=db_ok, message=db_message),
        )
    )
