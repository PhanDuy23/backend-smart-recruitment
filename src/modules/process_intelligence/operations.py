"""Current operational workload, independent of event history and LLM availability."""

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.recruitment_sessions.models import (
    JobDescriptionModel,
    RecruitmentSessionModel,
)
from modules.recruitment_sessions.progress import accepted_hires, deadline_status

STAGES = ('intake', 'screen', 'schedule', 'interview', 'offer', 'reply')
# One bucket per visible CV. Conflicting duplicate intake rows are unknown.
QUEUE_SQL = """
WITH open_cv AS (
    SELECT c.id, p.id AS candidate_id, c.recruitment_session_id AS sid,
           c.status, c.interview_schedule
    FROM cvs c JOIN recruitment_sessions s ON s.id=c.recruitment_session_id
    LEFT JOIN candidates p ON p.id=c.candidate_id
    WHERE s.status='OPEN' AND c.deleted_at IS NULL AND p.deleted_at IS NULL
), intake AS (
    SELECT c.id, min(i.intake_status) AS intake, min(i.screening_result) AS screening,
           count(DISTINCT (i.intake_status, i.screening_result)) AS states
    FROM open_cv c JOIN gmail_cv_imports i ON i.cv_id=c.id AND i.recruitment_session_id=c.sid
    GROUP BY c.id
), offer_state AS (
    SELECT c.id, CASE WHEN count(DISTINCT o.status)=1
                       AND count(o.status)=count(*)
                       AND bool_and(o.candidate_id IS NOT DISTINCT FROM c.candidate_id)
                      THEN min(o.status)
                      ELSE 'unknown' END AS status
    FROM open_cv c JOIN offers o ON o.cv_id=c.id AND o.recruitment_session_id=c.sid
    GROUP BY c.id
), classified AS (
    SELECT c.sid, CASE
      -- Conflicting sources cannot establish a reliable queue, even if another
      -- branch would otherwise classify the CV as scheduled or awaiting an offer.
      WHEN c.candidate_id IS NULL OR c.status IS NULL OR i.states > 1 THEN 'unknown'
      WHEN c.status NOT IN ('DRAFT','ACTIVE','ARCHIVED','CV_PASSED','CV_FAILED',
                            'INTERVIEW_PASSED','INTERVIEW_FAILED','HIRED') THEN 'unknown'
      WHEN o.status NOT IN ('PENDING_OFFER','OFFER_SET','OFFER_SENT',
                            'ACCEPTED','REJECTED','CANCELLED') THEN 'unknown'
      WHEN i.id IS NOT NULL AND (
        i.intake IS NULL OR i.screening IS NULL
        OR i.intake NOT IN ('PENDING_REVIEW','ACCEPTED','INVALID')
        OR i.screening NOT IN ('PENDING','PASSED','REJECTED')
        OR (i.intake <> 'ACCEPTED' AND i.screening <> 'PENDING')
      ) THEN 'unknown'
      WHEN (i.intake IN ('INVALID','PENDING_REVIEW') OR i.screening='REJECTED')
        AND (c.status IN ('CV_PASSED','INTERVIEW_PASSED','HIRED')
             OR o.status IN ('PENDING_OFFER','OFFER_SET','OFFER_SENT','ACCEPTED'))
        THEN 'unknown'
      WHEN (c.status IN ('CV_FAILED','INTERVIEW_FAILED')
            AND o.status IN ('PENDING_OFFER','OFFER_SET','OFFER_SENT','ACCEPTED'))
        OR (c.status='HIRED' AND o.status <> 'ACCEPTED') THEN 'unknown'
      WHEN c.status IN ('ARCHIVED','CV_FAILED','INTERVIEW_FAILED','HIRED')
        OR o.status IN ('ACCEPTED','REJECTED','CANCELLED') THEN 'finished'
      WHEN o.status='OFFER_SENT' THEN 'reply'
      WHEN o.status IN ('PENDING_OFFER','OFFER_SET') OR c.status='INTERVIEW_PASSED' THEN 'offer'
      WHEN i.intake='INVALID' OR i.screening='REJECTED' THEN 'finished'
      WHEN c.status='CV_PASSED' OR (i.intake='ACCEPTED' AND i.screening='PASSED') THEN
          CASE WHEN c.interview_schedule IS NULL OR c.interview_schedule ~ '^[[:space:]]*$'
               THEN 'schedule' ELSE 'interview' END
      WHEN i.intake='ACCEPTED' AND i.screening='PENDING' THEN 'screen'
      WHEN i.intake='PENDING_REVIEW' AND i.screening='PENDING' THEN 'intake'
      ELSE 'unknown' END AS stage
    FROM open_cv c LEFT JOIN intake i ON i.id=c.id
    LEFT JOIN offer_state o ON o.id=c.id
)
SELECT sid, stage, count(*) AS n FROM classified GROUP BY sid, stage
"""

_hires = accepted_hires().subquery()
_session = RecruitmentSessionModel.__table__.c
_jd = JobDescriptionModel.__table__.c
OPEN_SESSIONS = (
    select(
        _session.id,
        _session.jd_id,
        _session.updated_at,
        _jd.role.label('title'),
        _session.intake_code,
        _session.assigned_hr_id,
        _session.headcount,
        _session.sla_due_at,
        _session.application_deadline,
        func.coalesce(_hires.c.accepted, 0).label('accepted'),
    )
    .select_from(RecruitmentSessionModel.__table__)
    .join(JobDescriptionModel.__table__, _jd.id == _session.jd_id)
    .outerjoin(_hires, _hires.c.sid == _session.id)
    .where(_session.status == 'OPEN')
    .order_by(_session.sla_due_at.nulls_last(), _session.id)
)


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
    sessions = (await db.execute(OPEN_SESSIONS)).mappings().all()
    counts = (await db.execute(text(QUEUE_SQL))).mappings().all()
    # Legacy import records with no matching CV cannot be assigned a queue.
    orphans = dict(
        (
            await db.execute(
                text("""
        SELECT i.recruitment_session_id, count(DISTINCT i.cv_id)
               + count(*) FILTER (WHERE i.cv_id IS NULL)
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
