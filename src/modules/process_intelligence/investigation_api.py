"""Persist and poll HR Manager investigations without a CV worker dependency."""

import asyncio
import json
from typing import Annotated, Literal
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlactive import DBConnection
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from core.config import settings
from core.logger import get_app_logger
from modules.dashboard.api import require_hr_manager
from modules.process_intelligence.api import load_snapshot
from modules.process_intelligence.investigation_agent import (
    GeminiInvestigator,
    Investigation,
)
from modules.process_intelligence.investigation_tools import Stage
from modules.users.domain.entities import User
from shared.presentation.responses import DataResponse, data_response

Actor = Annotated[User, Depends(require_hr_manager)]
logger = get_app_logger('pi.investigation')
router = APIRouter(
    prefix='/process-intelligence/investigations',
    tags=['process intelligence'],
    route_class=DishkaRoute,
)

EXPIRE = text("""
    UPDATE pi.investigation SET status = CASE WHEN result ? 'as_of' THEN 'partial' ELSE 'failed' END,
        result = result || jsonb_build_object('interrupted', true)
    WHERE status = 'running' AND expires_at <= clock_timestamp()
""")


class InvestigationRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    run_id: UUID
    session_ids: list[UUID] = Field(min_length=1, max_length=12)
    objective: Literal['queue', 'benchmark', 'variants', 'coverage', 'coordination']
    stage: Stage
    focus_session_id: UUID | None = None


async def _save(conn: DBConnection, run_id: UUID, result: dict, status: str) -> bool:
    async with conn.async_sessionmaker() as db, db.begin():
        updated = await db.execute(
            text("""
            UPDATE pi.investigation AS i
            SET result=CAST(:result AS jsonb),
                status=CASE WHEN i.result ? 'cancel_requested' THEN 'cancelled' ELSE :status END
            WHERE i.id=:id AND i.status='running' AND i.expires_at > clock_timestamp()
                 AND EXISTS (SELECT 1 FROM users u WHERE u.id=i.owner_id AND u.is_active
                             AND u.deleted_at IS NULL AND lower(u.role::text)='hr_manager')
            RETURNING i.status
        """),
            {'id': run_id, 'result': json.dumps(result), 'status': status},
        )
        current = updated.scalar()
        if current:
            return current != 'cancelled'
        await db.execute(
            text("""
            UPDATE pi.investigation AS i SET status='cancelled',
              result=result || jsonb_build_object('access_revoked', true)
            WHERE i.id=:id AND i.status='running'
              AND NOT EXISTS (SELECT 1 FROM users u WHERE u.id=i.owner_id AND u.is_active
                              AND u.deleted_at IS NULL AND lower(u.role::text)='hr_manager')
        """),
            {'id': run_id},
        )
        return False


async def _execute(conn: DBConnection, request: InvestigationRequest) -> None:
    investigation = None
    try:
        async with asyncio.timeout(75):
            if not await _save(conn, request.run_id, {}, 'running'):
                return
            snapshot = await load_snapshot(
                conn,
                request.session_ids,
                detail=True,
                investigation=True,
                coordination=request.objective == 'coordination',
            )
            if request.focus_session_id:
                if len({row['jd'] for row in snapshot['sessions']}) != 1:
                    raise HTTPException(422, 'Tập phiên đối chứng đã thay đổi JD.')  # noqa: TRY301 - handled by the run failure checkpoint
                snapshot['sessions'].sort(
                    key=lambda row: row['id'] != request.focus_session_id
                )
            if (
                request.objective == 'coordination'
                and snapshot['sessions'][0]['status'] != 'OPEN'
            ):
                raise HTTPException(409, 'Phiên đã đóng trước khi bắt đầu điều tra.')
            investigation = Investigation(snapshot)

            async def checkpoint(progress: dict) -> bool:
                return await _save(conn, request.run_id, progress, 'running')

            status = await investigation.run(
                GeminiInvestigator(
                    settings.investigation,
                    coordination=request.objective == 'coordination',
                ),
                request.objective,
                request.stage,
                checkpoint,
            )
            await _save(conn, request.run_id, investigation.view(), status)
    except (HTTPException, TimeoutError, SQLAlchemyError) as exc:
        # Provider or DB error payloads can contain connection details.
        logger.warning('Investigation interrupted', error_type=type(exc).__name__)
        result = investigation.view() if investigation else {}
        message = (
            exc.detail
            if isinstance(exc, HTTPException)
            else 'Không thể đọc dữ liệu điều tra trong thời gian cho phép.'
        )
        result.setdefault('limitations', []).append(message)
        await _save(
            conn, request.run_id, result, 'partial' if investigation else 'failed'
        )


@router.post('', status_code=202)
async def start(
    request: InvestigationRequest,
    actor: Actor,
    tasks: BackgroundTasks,
    conn: FromDishka[DBConnection],
) -> DataResponse:
    request = request.model_copy(
        update={'session_ids': sorted(set(request.session_ids))}
    )
    payload = request.model_dump(mode='json')
    async with conn.async_sessionmaker() as db, db.begin():
        if not (
            await db.execute(text("SELECT to_regclass('pi.investigation')"))
        ).scalar():
            raise HTTPException(503, 'Cơ sở dữ liệu chưa có schema lưu lượt điều tra.')
        if not settings.investigation.api_key.get_secret_value().strip():
            raise HTTPException(503, 'Chưa cấu hình Gemini cho chức năng điều tra.')
        await db.execute(EXPIRE)
        sessions = (
            await db.execute(
                text("""
            SELECT id, jd_id, status FROM recruitment_sessions WHERE id = ANY(CAST(:ids AS uuid[]))
        """),
                {'ids': request.session_ids},
            )
        ).all()
        if len(sessions) != len(request.session_ids):
            raise HTTPException(404, 'Không tìm thấy phiên.')
        if request.objective == 'coordination' and not request.focus_session_id:
            raise HTTPException(422, 'Chọn phiên cần điều tra.')
        if request.focus_session_id is not None and (
            request.focus_session_id not in request.session_ids
            or len({s.jd_id for s in sessions}) != 1
        ):
            raise HTTPException(
                422, 'Phiên đối chứng phải nằm cùng JD với phiên điều tra.'
            )
        if request.objective == 'coordination' and not any(
            s.id == request.focus_session_id and s.status == 'OPEN' for s in sessions
        ):
            raise HTTPException(409, 'Phiên cần điều phối đã đóng.')
        inserted = (
            await db.execute(
                text("""
            INSERT INTO pi.investigation (id, owner_id, request, status)
            VALUES (:id, :owner, CAST(:request AS jsonb), 'running')
            ON CONFLICT DO NOTHING RETURNING id
        """),
                {
                    'id': request.run_id,
                    'owner': actor.id,
                    'request': json.dumps(payload),
                },
            )
        ).scalar()
        if not inserted:
            existing = (
                await db.execute(
                    text("""
                SELECT request FROM pi.investigation WHERE id=:id AND owner_id=:owner
            """),
                    {'id': request.run_id, 'owner': actor.id},
                )
            ).scalar()
            if existing != payload:
                raise HTTPException(
                    409, 'Đang có lượt điều tra hoặc mã lượt yêu cầu đã được sử dụng.'
                )
    if inserted:
        tasks.add_task(_execute, conn, request)
    return data_response({'run_id': request.run_id})


@router.get('')
async def recent(actor: Actor, conn: FromDishka[DBConnection]) -> DataResponse:
    async with conn.async_sessionmaker() as db:
        if not (
            await db.execute(text("SELECT to_regclass('pi.investigation')"))
        ).scalar():
            return data_response([])
        rows = await db.execute(
            text("""
            SELECT id AS run_id, created_at, request FROM pi.investigation
            WHERE owner_id=:owner ORDER BY created_at DESC LIMIT 12
        """),
            {'owner': actor.id},
        )
        return data_response([dict(row) for row in rows.mappings()])


@router.get('/{run_id}')
async def get_run(
    run_id: UUID, actor: Actor, conn: FromDishka[DBConnection]
) -> DataResponse:
    async with conn.async_sessionmaker() as db, db.begin():
        await db.execute(EXPIRE)
        row = (
            (
                await db.execute(
                    text("""
            SELECT id AS run_id, status, request, result FROM pi.investigation
            WHERE id=:id AND owner_id=:owner
        """),
                    {'id': run_id, 'owner': actor.id},
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise HTTPException(404, 'Không tìm thấy lượt điều tra.')
        return data_response(dict(row))


@router.post('/{run_id}/cancel')
async def cancel(
    run_id: UUID, actor: Actor, conn: FromDishka[DBConnection]
) -> DataResponse:
    async with conn.async_sessionmaker() as db, db.begin():
        row = (
            await db.execute(
                text("""
            SELECT status FROM pi.investigation WHERE id=:id AND owner_id=:owner FOR UPDATE
        """),
                {'id': run_id, 'owner': actor.id},
            )
        ).scalar()
        if row is None:
            raise HTTPException(404, 'Không tìm thấy lượt điều tra.')
        if row == 'running':
            # Keep the execution slot for this bounded run until its next checkpoint or expiry.
            await db.execute(
                text("""
                UPDATE pi.investigation SET result=result || jsonb_build_object('cancel_requested', true)
                WHERE id=:id
            """),
                {'id': run_id},
            )
        return data_response({'run_id': run_id})
