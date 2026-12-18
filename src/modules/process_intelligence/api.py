"""Recruitment resource allocation for HR Managers."""

from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlactive import DBConnection
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from modules.dashboard.api import require_hr_manager
from modules.process_intelligence.coordination import operations_snapshot, read_handoff
from modules.recruitment_sessions.dtos import UpdateSessionRequest
from modules.recruitment_sessions.service import JdError
from modules.recruitment_sessions.sessions_service import RecruitmentSessionService
from modules.users.domain.entities import User
from shared.presentation.responses import DataResponse, data_response

HANDOFF_CHANGED = (
    'Dữ liệu tuyển dụng đã thay đổi. '
    'Vui lòng cập nhật để xem phương án điều phối mới nhất.'
)


router = APIRouter(
    prefix='/process-intelligence',
    tags=['recruitment resource allocation'],
    dependencies=[Depends(require_hr_manager)],
    route_class=DishkaRoute,
)


@router.get('/operations')
async def operations(conn: FromDishka[DBConnection]) -> DataResponse:
    return data_response(await operations_snapshot(conn))


class ConfirmHandoff(BaseModel):
    model_config = ConfigDict(extra='forbid')
    hr_id: UUID
    version: str = Field(pattern=r'^[0-9a-f]{64}$')
    reviewed: StrictBool


@router.get('/operations/{sid}/handoff')
async def handoff_preview(sid: UUID, conn: FromDishka[DBConnection]) -> DataResponse:
    async with conn.async_sessionmaker() as db:
        await db.execute(
            text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        )
        proposal = await read_handoff(db, sid)
    if proposal is None:
        raise HTTPException(409, HANDOFF_CHANGED)
    return data_response(proposal)


@router.post('/operations/{sid}/handoff')
async def confirm_handoff(
    sid: UUID,
    request: ConfirmHandoff,
    actor: Annotated[User, Depends(require_hr_manager)],
    conn: FromDishka[DBConnection],
) -> DataResponse:
    if not request.reviewed:
        raise HTTPException(422, 'Cần xác nhận đã kiểm tra công việc dở dang.')

    async def check(db: AsyncSession) -> None:
        plan = await read_handoff(db, sid, confirm_target=request.hr_id)
        if not plan or not any(
            c['id'] == request.hr_id
            and c['version'] == request.version
            and c['confirmable']
            for c in plan['choices']
        ):
            raise HTTPException(409, HANDOFF_CHANGED)

    try:
        session = await RecruitmentSessionService(conn).update(
            sid,
            UpdateSessionRequest(assigned_hr_id=request.hr_id),
            actor_id=actor.id,
            check_handoff=check,
        )
    except JdError as exc:
        if exc.status in (400, 404, 409):
            raise HTTPException(409, HANDOFF_CHANGED) from None
        raise HTTPException(exc.status, exc.detail) from None
    except DBAPIError as exc:
        if getattr(exc.orig, 'sqlstate', None) in ('40001', '40P01'):
            raise HTTPException(409, HANDOFF_CHANGED) from None
        raise
    return data_response(
        {'session_id': session.id, 'assigned_hr_id': session.assigned_hr_id}
    )
