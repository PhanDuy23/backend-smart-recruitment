import asyncio
import json
import time
from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    WebSocket,
    WebSocketDisconnect,
)
from sqlactive import DBConnection
from sqlalchemy import select

from core.config import settings
from modules.auth.infrastructure.tokens import (
    AccessTokenService,
    InvalidAccessTokenError,
    TokenConfigurationError,
)
from modules.auth.presentation.dependencies import get_current_user
from modules.notifications.dtos import (
    NotificationPage,
    NotificationResponse,
    ReadAllRequest,
)
from modules.notifications.realtime import manager
from modules.notifications.service import NotificationService
from modules.users.domain.entities import User
from modules.users.infrastructure.persistence.models.orm import UserModel
from shared.presentation.responses import DataResponse, data_response

router = APIRouter(
    prefix='/notifications', tags=['notifications'], route_class=DishkaRoute
)
HEARTBEAT_SECONDS = 25


@router.websocket('/ws')
async def notification_socket(websocket: WebSocket) -> None:
    """First frame: {"type": "auth", "access_token": "..."}."""
    origin = websocket.headers.get('origin')
    allowed = [value.strip() for value in settings.cors.allow_origins.split(',')]
    if origin and '*' not in allowed and origin not in allowed:
        await websocket.close(code=4403)
        return
    await websocket.accept()
    container = websocket.app.state.dishka_container
    try:
        raw = await asyncio.wait_for(websocket.receive_text(), timeout=5)
        if len(raw) > 8192:
            await websocket.close(code=4401)
            return
        credentials = json.loads(raw)
        if not isinstance(credentials, dict) or credentials.get('type') != 'auth':
            await websocket.close(code=4401)
            return
        token = credentials.get('access_token')
        if not isinstance(token, str) or not token:
            await websocket.close(code=4401)
            return
        token_service = await container.get(AccessTokenService)
        user_id = token_service.verify(token)
        db = await container.get(DBConnection)
        async with db.async_sessionmaker() as session:
            user = await session.scalar(
                select(UserModel.id).where(
                    UserModel.id == user_id,
                    UserModel.is_active.is_(True),
                    UserModel.deleted_at.is_(None),
                )
            )
        if user is None:
            await websocket.close(code=4401)
            return
    except (InvalidAccessTokenError, ValueError, TimeoutError, TypeError):
        await websocket.close(code=4401)
        return
    except WebSocketDisconnect:
        return
    except TokenConfigurationError:
        await websocket.close(code=1011)
        return
    except Exception:
        await websocket.close(code=1011)
        return

    await manager.connect(user_id, websocket, lambda: token_service.verify(token))
    try:
        await manager.send(websocket, {'type': 'notification.connected', 'data': {}})
        next_account_check = time.monotonic() + HEARTBEAT_SECONDS
        while True:
            remaining = max(0.01, next_account_check - time.monotonic())
            try:
                message = await asyncio.wait_for(
                    websocket.receive_text(), timeout=remaining
                )
                if len(message) > 1024:
                    await websocket.close(code=1009)
                    break
            except TimeoutError:
                pass
            # Revalidate expiration and account state throughout long connections.
            token_service.verify(token)
            if time.monotonic() < next_account_check:
                continue
            next_account_check = time.monotonic() + HEARTBEAT_SECONDS
            async with db.async_sessionmaker() as session:
                active = await session.scalar(
                    select(UserModel.id).where(
                        UserModel.id == user_id,
                        UserModel.is_active.is_(True),
                        UserModel.deleted_at.is_(None),
                    )
                )
            if active is None:
                await websocket.close(code=4401)
                break
            await manager.send(websocket, {'type': 'ping', 'data': {}})
    except InvalidAccessTokenError:
        await websocket.close(code=4401)
    except WebSocketDisconnect:
        pass
    except Exception:
        # No credentials or incoming payloads are included in logs/errors.
        try:
            await websocket.close(code=1011)
        except (RuntimeError, WebSocketDisconnect):
            pass
    finally:
        manager.disconnect(user_id, websocket)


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
    updated = await service.read_all(actor.id, dto.before)
    if updated:
        manager.schedule(actor.id, {'type': 'notification.read', 'data': {}})
    return {
        'success': True,
        'data': {'updated_count': updated},
    }


@router.patch('/{identity}/read')
async def read(
    identity: UUID, actor: Actor, service: FromDishka[NotificationService]
) -> DataResponse[NotificationResponse]:
    row = await service.read(actor.id, identity)
    if row is None:
        raise HTTPException(404, 'Không tìm thấy thông báo.')
    manager.schedule(
        actor.id, {'type': 'notification.read', 'data': {'id': str(identity)}}
    )
    return data_response(row)
