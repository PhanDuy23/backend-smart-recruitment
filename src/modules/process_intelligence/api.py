"""Current-snapshot process analytics for HR Managers."""

from collections import defaultdict
from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlactive import DBConnection
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from modules.dashboard.api import require_hr_manager
from modules.process_intelligence.coordination import read_handoff, workload_evidence
from modules.process_intelligence.investigation_tools import RECENT_HOURS
from modules.process_intelligence.mining import METRICS, analyze, compare_sessions
from modules.process_intelligence.operations import operations_snapshot, read_operations
from modules.recruitment_sessions.dtos import UpdateSessionRequest
from modules.recruitment_sessions.service import JdError
from modules.recruitment_sessions.sessions_service import RecruitmentSessionService
from modules.users.domain.entities import User
from shared.presentation.responses import DataResponse, data_response

EVENT_LIMIT = 100_000
INVESTIGATION_EVENT_LIMIT = 10_000

router = APIRouter(
    prefix='/process-intelligence',
    tags=['process intelligence'],
    dependencies=[Depends(require_hr_manager)],
    route_class=DishkaRoute,
)


@router.get('/operations')
async def operations(conn: FromDishka[DBConnection]) -> DataResponse:
    return data_response(await operations_snapshot(conn))


async def report(conn: DBConnection, ids: list[UUID], *, detail: bool) -> DataResponse:
    return data_response(await load_snapshot(conn, ids, detail=detail))


async def load_snapshot(  # noqa: C901 - retain the shared read and aggregation in one snapshot
    conn: DBConnection,
    ids: list[UUID],
    *,
    detail: bool,
    investigation: bool = False,
    coordination: bool = False,
) -> dict:
    params = {'ids': ids or None}
    limit = INVESTIGATION_EVENT_LIMIT if investigation else EVENT_LIMIT
    async with conn.async_sessionmaker() as db:
        await db.execute(
            text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        )
        if investigation:
            await db.execute(text("SET LOCAL statement_timeout = '5s'"))
        if not (
            await db.execute(text("SELECT to_regclass('pi.application_trace')"))
        ).scalar():
            raise HTTPException(
                503, 'Nhật ký quy trình chưa được kích hoạt trên cơ sở dữ liệu này.'
            )
        cutoff = (await db.execute(text('SELECT transaction_timestamp()'))).scalar()
        workload = await read_operations(db) if coordination else None
        sessions = (
            (
                await db.execute(
                    text("""
          SELECT s.id, s.jd_id AS jd, j.role AS title, s.created_at AS opened, s.status,
                 (SELECT count(*) FROM cvs c WHERE c.recruitment_session_id=s.id AND c.deleted_at IS NULL) AS total
          FROM recruitment_sessions s JOIN job_descriptions j ON j.id=s.jd_id
          WHERE CAST(:ids AS uuid[]) IS NULL OR s.id = ANY(CAST(:ids AS uuid[]))
          ORDER BY s.created_at,s.id
        """),
                    params,
                )
            )
            .mappings()
            .all()
        )
        if ids and len(set(ids)) != len(sessions):
            raise HTTPException(404, 'Không tìm thấy phiên.')
        rows = (
            (
                await db.execute(
                    text("""
          SELECT e.session_id,e.cv_id,e.id,e.activity,e.facts,e.occurred_at,e.recorded_at,e.origin,e.source_table,e.source_id,
                 c.status AS cv_status, c.interview_schedule IS NOT NULL AS has_schedule
          FROM pi.application_trace e JOIN cvs c ON c.id=e.cv_id AND c.recruitment_session_id=e.session_id
          WHERE (CAST(:ids AS uuid[]) IS NULL OR e.session_id = ANY(CAST(:ids AS uuid[])))
          AND c.deleted_at IS NULL AND e.origin <> 'snapshot'
          AND e.occurred_at <= transaction_timestamp() AND e.recorded_at <= transaction_timestamp()
          ORDER BY e.session_id,e.cv_id,e.occurred_at,e.id LIMIT :row_limit
        """),
                    {
                        **params,
                        'row_limit': limit + 1,
                    },
                )
            )
            .mappings()
            .all()
        )
        if len(rows) > limit:
            raise HTTPException(
                422, 'Phạm vi vượt giới hạn sự kiện. Hãy chọn ít phiên hơn.'
            )

    def compute() -> dict:
        grouped = defaultdict(list)
        for row in rows:
            grouped[row['session_id']].append(row)
        items = []
        for session in sessions:
            events = grouped[session['id']]
            analysis = analyze(
                events,
                session['total'],
                cutoff,
                session['opened'],
                is_open=session['status'] == 'OPEN',
            )
            queues = analysis['inspect_flow']['queues']
            # Observed queue pressure in case-hours. Not a causal attribution.
            pressure = sum(r[2] for q in queues for r in q['evidence'])
            result = dict(
                session,
                pressure_hours=pressure,
                waiting=sum(q['age_hours']['n'] for q in queues),
                get_coverage=analysis['get_coverage'],
                baseline=analysis['baseline'],
                bottlenecks=[
                    {
                        'stage': r['stage'],
                        'open_age': r['open_age'],
                        'completed_wait': r['completed_wait'],
                    }
                    for r in analysis['inspect_flow']['stages']
                    if r['bottleneck']
                ],
            )
            result['stage_signals'] = [
                {
                    'stage': r['stage'],
                    'age': r['open_age'],
                    'completed': r['completed_wait'],
                    'bottleneck': r['bottleneck'],
                    'old_cases': sum(
                        age >= RECENT_HOURS for _, _, age in r['open_evidence']
                    ),
                }
                for r in analysis['inspect_flow']['stages']
                if r['open_age']
            ]
            if workload:
                result['workload'] = workload_evidence(workload, session['id'])
            if detail:
                result.update(analysis)
                result['events'] = [dict(e) for e in events]
            items.append(result)
        compare_sessions(items, cutoff)
        by_stage = defaultdict(list)
        for item in items:
            for finding in item['bottlenecks']:
                by_stage[finding['stage']].append(item['id'])
        return {
            'as_of': cutoff,
            'watermark': max((row['id'] for row in rows), default=None),
            'sessions': sorted(items, key=lambda r: -r['pressure_hours']),
            'metrics': METRICS,
            'common_bottlenecks': {
                stage: sessions
                for stage, sessions in by_stage.items()
                if len(sessions) > 1
            },
        }

    return await run_in_threadpool(compute)


@router.get('/portfolio')
async def portfolio(
    conn: FromDishka[DBConnection],
    session_id: Annotated[list[UUID] | None, Query()] = None,
) -> DataResponse:
    return await report(conn, session_id or [], detail=False)


@router.get('/sessions/{session_id}')
async def session_detail(
    session_id: UUID, conn: FromDishka[DBConnection]
) -> DataResponse:
    return await report(conn, [session_id], detail=True)


@router.get('/sessions')
async def session_choices(conn: FromDishka[DBConnection]) -> DataResponse:
    """Allow narrowing a portfolio even when the all-session event limit is exceeded."""
    async with conn.async_sessionmaker() as db:
        rows = await db.execute(
            text("""
            SELECT s.id, s.jd_id AS jd, j.role AS title FROM recruitment_sessions s
            JOIN job_descriptions j ON j.id=s.jd_id ORDER BY s.created_at,s.id
        """)
        )
        return data_response({'sessions': [dict(row) for row in rows.mappings()]})


@router.get('/operations/signals')
async def process_signals(conn: FromDishka[DBConnection]) -> DataResponse:
    snapshot = await load_snapshot(conn, [], detail=False)
    return data_response(
        {
            'as_of': snapshot['as_of'],
            'sessions': [
                {
                    k: row[k]
                    for k in (
                        'id',
                        'jd',
                        'title',
                        'status',
                        'stage_signals',
                        'comparison',
                        'get_coverage',
                    )
                }
                for row in snapshot['sessions']
            ],
        }
    )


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
        raise HTTPException(409, 'Phiên không còn mở.')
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
        plan = await read_handoff(db, sid)
        if not plan or not any(
            c['id'] == request.hr_id and c['version'] == request.version
            for c in plan['choices']
        ):
            raise HTTPException(
                409,
                'Phân công hoặc khối lượng công việc đã thay đổi. Vui lòng xem lại phương án.',
            )

    try:
        session = await RecruitmentSessionService(conn).update(
            sid,
            UpdateSessionRequest(assigned_hr_id=request.hr_id),
            actor_id=actor.id,
            check_handoff=check,
        )
    except JdError as exc:
        raise HTTPException(exc.status, exc.detail) from None
    except DBAPIError as exc:
        if getattr(exc.orig, 'sqlstate', None) in ('40001', '40P01'):
            raise HTTPException(
                409, 'Có thay đổi đồng thời. Vui lòng xem lại phương án.'
            ) from None
        raise
    return data_response(
        {'session_id': session.id, 'assigned_hr_id': session.assigned_hr_id}
    )
