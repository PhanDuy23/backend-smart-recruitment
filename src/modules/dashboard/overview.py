"""Period KPIs and bounded table projections for the HR Manager dashboard."""

from datetime import datetime

from sqlalchemy import ColumnElement, RowMapping, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from modules.recruitment_sessions.models import (
    JobDescriptionModel as Job,
)
from modules.recruitment_sessions.models import (
    RecruitmentSessionModel as Session,
)
from modules.recruitment_sessions.progress import accepted_hires, deadline_status
from modules.users.infrastructure.persistence.models.orm import UserModel

PAGE_SIZE = 20
CHART_SIZE = 6


def classify(row: RowMapping, now: datetime) -> tuple[str, str | None]:
    if row.status == 'CLOSED' or row.headcount <= row.hired_count:
        return 'completed', None
    deadline = deadline_status(row.sla_due_at, now, row.headcount - row.hired_count)
    if deadline == 'overdue':
        return 'missed', deadline
    return ('expiring' if deadline else 'active'), deadline


async def overview_page(
    db: AsyncSession,
    now: datetime,
    start: datetime | None,
    end: datetime | None,
    group: str,
    page: int,
) -> dict:
    scope = select(Session.id)
    pending = select(Job.id).where(Job.status.in_(('PENDING_COMPLETION', 'COMPLETED')))
    if start is not None and end is not None:

        def in_period(*dates) -> ColumnElement[bool]:
            return or_(*((date >= start) & (date < end) for date in dates))

        scope = scope.where(
            in_period(
                Session.created_at,
                Session.updated_at,
                Session.application_deadline,
                Session.sla_due_at,
            )
        )
        pending = pending.where(in_period(Job.created_at, Job.updated_at))

    hires = accepted_hires(scope).subquery()
    # Stream only the fields needed for the shared Phase 1 classification.
    # Load labels only for the six chart rows and the requested table page.
    query = (
        select(
            Session.id,
            Session.status,
            Session.headcount,
            Session.sla_due_at,
            func.coalesce(hires.c.accepted, 0).label('hired_count'),
        )
        .outerjoin(hires, hires.c.sid == Session.id)
        .where(Session.id.in_(scope))
        .order_by(Session.created_at.desc(), Session.id)
        .execution_options(yield_per=256)
    )
    counts = dict.fromkeys(('active', 'completed', 'expiring', 'missed', 'all'), 0)
    offset = (page - 1) * PAGE_SIZE
    chart, items = [], []
    rows = await db.stream(query)
    async for row in rows.mappings():
        bucket, deadline = classify(row, now)
        counts[bucket] += 1
        counts['all'] += 1
        on_page = (
            group in ('all', bucket) and offset < counts[group] <= offset + PAGE_SIZE
        )
        if len(chart) < CHART_SIZE or on_page:
            item = dict(row, deadline=deadline, bucket=bucket)
            if len(chart) < CHART_SIZE:
                chart.append(item)
            if on_page:
                items.append(item)

    visible = chart + items
    if visible:
        labels = await db.execute(
            select(
                Session.id,
                Session.intake_code,
                Job.role.label('jd_role'),
                Job.level.label('jd_level'),
                UserModel.fullname.label('assigned_hr_name'),
            )
            .select_from(Session)
            .join(Job, Job.id == Session.jd_id)
            .outerjoin(UserModel, UserModel.id == Session.assigned_hr_id)
            .where(Session.id.in_([item['id'] for item in visible]))
        )
        by_id = {label.id: label for label in labels.mappings()}
        for item in visible:
            item.update(by_id[item['id']])

    counts['pending_jds'] = (
        await db.execute(select(func.count()).select_from(pending.subquery()))
    ).scalar_one()
    jobs = []
    if group == 'pending_jds':
        result = await db.execute(
            select(
                Job.id,
                Job.role,
                Job.level,
                Job.work_location,
                Job.created_at,
                Job.status,
                UserModel.fullname.label('creator_name'),
            )
            .join(UserModel, UserModel.id == Job.created_by)
            .where(Job.id.in_(pending))
            .order_by(Job.created_at.desc(), Job.id)
            .offset(offset)
            .limit(PAGE_SIZE)
        )
        jobs = [dict(row) for row in result.mappings()]
    return {
        'as_of': now,
        'counts': counts,
        'progress': chart,
        'sessions': items,
        'jobs': jobs,
        'page_size': PAGE_SIZE,
    }
