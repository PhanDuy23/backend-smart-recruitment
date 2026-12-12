"""Current operational workload, independent of event history and LLM availability."""

from datetime import datetime, timedelta

from sqlactive import DBConnection
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.dashboard.workload import aware

STAGES = ('intake', 'screen', 'schedule', 'interview', 'offer', 'reply')
# One bucket per visible CV. Conflicting duplicate intake rows are unknown.
QUEUE_SQL = """
WITH open_cv AS (
    SELECT c.id, c.recruitment_session_id AS sid, c.status, c.interview_schedule
    FROM cvs c JOIN recruitment_sessions s ON s.id=c.recruitment_session_id
    JOIN candidates p ON p.id=c.candidate_id
    WHERE s.status='OPEN' AND c.deleted_at IS NULL AND p.deleted_at IS NULL
), intake AS (
    SELECT c.id, min(i.intake_status) AS intake, min(i.screening_result) AS screening,
           count(DISTINCT i.intake_status || '/' || i.screening_result) AS states
    FROM open_cv c JOIN gmail_cv_imports i ON i.cv_id=c.id AND i.recruitment_session_id=c.sid
    GROUP BY c.id
), offer_state AS (
    SELECT c.id, CASE WHEN count(DISTINCT o.status)=1 THEN min(o.status)
                      ELSE 'unknown' END AS status
    FROM open_cv c JOIN offers o ON o.cv_id=c.id AND o.recruitment_session_id=c.sid
    GROUP BY c.id
), classified AS (
    SELECT c.sid, CASE
      WHEN c.status IN ('ARCHIVED','CV_FAILED','INTERVIEW_FAILED','HIRED')
        OR o.status IN ('ACCEPTED','REJECTED','CANCELLED') THEN 'finished'
      WHEN o.status='OFFER_SENT' THEN 'reply'
      WHEN o.status='unknown' THEN 'unknown'
      WHEN o.status IN ('PENDING_OFFER','OFFER_SET') OR c.status='INTERVIEW_PASSED' THEN 'offer'
      WHEN c.status='CV_PASSED' THEN
          CASE WHEN nullif(trim(c.interview_schedule),'') IS NULL THEN 'schedule' ELSE 'interview' END
      WHEN i.states <> 1 THEN 'unknown'
      WHEN i.intake='INVALID' OR i.screening='REJECTED' THEN 'finished'
      WHEN i.intake='ACCEPTED' AND i.screening='PASSED' THEN
          CASE WHEN nullif(trim(c.interview_schedule),'') IS NULL THEN 'schedule' ELSE 'interview' END
      WHEN i.intake='ACCEPTED' AND i.screening='PENDING' THEN 'screen'
      WHEN i.intake='PENDING_REVIEW' AND i.screening='PENDING' THEN 'intake'
      ELSE 'unknown' END AS stage
    FROM open_cv c LEFT JOIN intake i ON i.id=c.id
    LEFT JOIN offer_state o ON o.id=c.id
)
SELECT sid, stage, count(*) AS n FROM classified GROUP BY sid, stage
"""

SESSIONS_SQL = """
SELECT s.id, s.jd_id, s.updated_at, j.role AS title, s.intake_code, s.assigned_hr_id, s.headcount,
       s.sla_due_at, s.application_deadline, count(DISTINCT o.cv_id) AS accepted
FROM recruitment_sessions s JOIN job_descriptions j ON j.id=s.jd_id
LEFT JOIN offers o ON o.recruitment_session_id=s.id AND o.status='ACCEPTED'
    AND EXISTS (SELECT 1 FROM cvs c WHERE c.id=o.cv_id AND c.recruitment_session_id=s.id)
WHERE s.status='OPEN'
GROUP BY s.id, j.role, s.intake_code, s.assigned_hr_id, s.headcount, s.sla_due_at, s.application_deadline
ORDER BY s.sla_due_at IS NULL, s.sla_due_at, s.id
"""


def deadline_status(due: datetime | None, now: datetime, missing: int) -> str | None:
    if due is None or not missing:
        return None
    remaining = aware(due) - now
    if remaining < timedelta():
        return 'overdue'
    if remaining <= timedelta(days=2):
        return 'urgent'
    if remaining <= timedelta(days=5):
        return 'near'
    return None


async def operations_snapshot(conn: DBConnection) -> dict:
    async with conn.async_sessionmaker() as db:
        await db.execute(
            text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        )
        snapshot = await read_operations(db)
        snapshot['alerts'] = [
            s for s in snapshot['sessions'] if s['deadline'] or s['needs_hr']
        ]

        def workload_order(hr: dict) -> tuple:
            return (
                bool(hr['unknown'] or hr['unmatched']),
                hr['near'] + hr['overdue'],
                sum(hr['queues'].values()),
                hr['sessions'],
            )

        ranked = sorted(snapshot['staff'], key=workload_order)
        snapshot['new_session_candidates'] = [
            hr['id']
            for hr in ranked
            if not hr['unknown']
            and not hr['unmatched']
            and workload_order(hr) == workload_order(ranked[0])
        ]
        return snapshot


async def read_operations(db: AsyncSession) -> dict:
    now = (await db.execute(text('SELECT transaction_timestamp()'))).scalar_one()
    staff = (
        (
            await db.execute(
                text("""
        SELECT id, fullname FROM users
        WHERE role='HR' AND is_active AND deleted_at IS NULL ORDER BY fullname, id
    """)
            )
        )
        .mappings()
        .all()
    )
    sessions = (await db.execute(text(SESSIONS_SQL))).mappings().all()
    counts = (await db.execute(text(QUEUE_SQL))).mappings().all()
    # Legacy import records with no matching CV cannot be assigned a queue.
    orphans = dict(
        (
            await db.execute(
                text("""
        SELECT i.recruitment_session_id, count(DISTINCT i.cv_id)
        FROM gmail_cv_imports i JOIN recruitment_sessions s ON s.id=i.recruitment_session_id
        WHERE s.status='OPEN' AND NOT EXISTS
          (SELECT 1 FROM cvs c WHERE c.id=i.cv_id AND c.recruitment_session_id=s.id)
        GROUP BY i.recruitment_session_id
    """)
            )
        ).all()
    )

    queues = {}
    for row in counts:
        queues.setdefault(row['sid'], {})[row['stage']] = row['n']
    staff_by_id = {
        hr['id']: dict(
            hr,
            sessions=0,
            near=0,
            overdue=0,
            missing=0,
            queues=dict.fromkeys(STAGES, 0),
            unknown=0,
            unmatched=0,
        )
        for hr in staff
    }
    open_sessions = []
    for session in sessions:
        sid = session['id']
        hr = staff_by_id.get(session['assigned_hr_id'])
        missing = max(0, session['headcount'] - session['accepted'])
        deadline = deadline_status(session['sla_due_at'], now, missing)
        buckets = queues.get(sid, {})
        known = {stage: buckets.get(stage, 0) for stage in STAGES}
        unknown = buckets.get('unknown', 0)
        unmatched = orphans.get(sid, 0)
        if hr:
            hr['sessions'] += 1
            hr['near'] += deadline in ('urgent', 'near')
            hr['overdue'] += deadline == 'overdue'
            hr['missing'] += missing
            hr['unknown'] += unknown
            hr['unmatched'] += unmatched
            for stage, count in known.items():
                hr['queues'][stage] += count
        open_sessions.append(
            dict(
                session,
                missing=missing,
                deadline=deadline,
                needs_hr=not hr,
                hr_name=hr['fullname'] if hr else None,
                queues=known,
                unknown=unknown,
                unmatched=unmatched,
            )
        )
    priority = {'overdue': 0, 'urgent': 1, None: 2, 'near': 3}
    open_sessions.sort(key=lambda s: priority[s['deadline']])
    return {
        'as_of': now,
        'sessions': open_sessions,
        'staff': list(staff_by_id.values()),
    }
