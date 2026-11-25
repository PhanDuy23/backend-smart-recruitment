from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, HTTPException, Query

from modules.auth.presentation.dependencies import get_current_user
from modules.notifications.dtos import (
    NotificationPage,
    NotificationResponse,
    ReadAllRequest,
)
from modules.notifications.service import NotificationService
from modules.users.domain.entities import User
from shared.presentation.responses import DataResponse, data_response

router = APIRouter(
    prefix='/notifications', tags=['notifications'], route_class=DishkaRoute
)
Actor = Annotated[User, Depends(get_current_user)]


@router.get('')
async def listing(
    actor: Actor,
    service: FromDishka[NotificationService],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    is_read: bool | None = None,
    event_type: Annotated[str | None, Query(max_length=80)] = None,
) -> DataResponse[NotificationPage]:
    return data_response(
        await service.listing(
            actor.id,
            page=page,
            page_size=page_size,
            is_read=is_read,
            event_type=event_type,
        )
    )


@router.get('/unread-count')
async def unread_count(actor: Actor, service: FromDishka[NotificationService]) -> dict:
    return {'success': True, 'data': {'count': await service.unread_count(actor.id)}}


@router.post('/read-all')
async def read_all(
    dto: ReadAllRequest, actor: Actor, service: FromDishka[NotificationService]
) -> dict:
    return {
        'success': True,
        'data': {'updated_count': await service.read_all(actor.id, dto.before)},
    }


@router.patch('/{identity}/read')
async def read(
    identity: UUID, actor: Actor, service: FromDishka[NotificationService]
) -> DataResponse[NotificationResponse]:
    row = await service.read(actor.id, identity)
    if row is None:
        raise HTTPException(404, 'Không tìm thấy thông báo.')
    return data_response(row)
