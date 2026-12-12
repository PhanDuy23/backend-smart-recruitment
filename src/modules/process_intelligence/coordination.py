"""Whole-session handoff arithmetic for the current HR Manager portfolio."""

import hashlib
import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.process_intelligence.operations import read_operations


def profile(row: dict) -> dict:
    return {
        key: row[key]
        for key in (
            'sessions',
            'queues',
            'missing',
            'near',
            'overdue',
            'unknown',
            'unmatched',
        )
    }


def shift(hr: dict, session: dict, direction: int) -> dict:
    before = profile(hr)
    delta = {
        'sessions': 1,
        'missing': session['missing'],
        'near': int(session['deadline'] in ('near', 'urgent')),
        'overdue': int(session['deadline'] == 'overdue'),
        'unknown': session['unknown'],
        'unmatched': session['unmatched'],
    }
    return {
        **{k: before[k] + direction * v for k, v in delta.items()},
        'queues': {
            k: n + direction * session['queues'][k] for k, n in before['queues'].items()
        },
    }


def waiting(profile: dict) -> int:
    return sum(profile['queues'].values())


def options_for(snapshot: dict, sid: UUID, mail: dict | None = None) -> dict | None:
    session = next((s for s in snapshot['sessions'] if s['id'] == sid), None)
    if not session:
        return None
    source = next(
        (h for h in snapshot['staff'] if h['id'] == session['assigned_hr_id']), None
    )
    after_source = shift(source, session, -1) if source else None
    choices = []
    for hr in snapshot['staff']:
        if hr == source:
            continue
        after = shift(hr, session, 1)
        # A transfer must reduce session imbalance without increasing the gap in pending CV.
        balanced = source is None or (
            abs(after_source['sessions'] - after['sessions'])
            < abs(source['sessions'] - hr['sessions'])
            and abs(waiting(after_source) - waiting(after))
            <= abs(waiting(source) - waiting(hr))
            and not any(h['unknown'] or h['unmatched'] for h in (source, hr))
        )
        material = [session, source, hr, mail]
        version = hashlib.sha256(
            json.dumps(material, sort_keys=True, default=str).encode()
        ).hexdigest()
        choices.append(
            {
                'id': hr['id'],
                'name': hr['fullname'],
                'before': profile(hr),
                'after': after,
                'suggested': balanced,
                'version': version,
            }
        )
    choices.sort(
        key=lambda h: (
            not h['suggested'],
            h['after']['near'] + h['after']['overdue'],
            waiting(h['after']),
            h['after']['sessions'],
            h['name'],
        )
    )
    return {
        'session': session,
        'pending_mail': mail,
        'source': profile(source) if source else None,
        'after_source': after_source,
        'choices': choices,
    }


def workload_evidence(snapshot: dict, sid: UUID) -> dict:
    plan = options_for(snapshot, sid)
    if not plan:
        return {'available': False}
    return {
        'available': True,
        'eligible_alternatives': len(plan['choices']),
        'suggested_alternatives': sum(c['suggested'] for c in plan['choices']),
        'incomplete_portfolio': any(
            h['unknown'] or h['unmatched'] for h in snapshot['staff']
        ),
        'best_tradeoff': (
            {
                'before': plan['choices'][0]['before'],
                'after': plan['choices'][0]['after'],
                'after_source': plan['after_source'],
            }
            if plan['choices']
            else None
        ),
        'assigned': not plan['session']['needs_hr'],
        'source': plan['source'],
        'session_queues': plan['session']['queues'],
        'unclassified': plan['session']['unknown'] + plan['session']['unmatched'],
    }


async def read_handoff(db: AsyncSession, sid: UUID) -> dict | None:
    snapshot = await read_operations(db)
    rows = await db.execute(
        text("""
        SELECT status, count(*) FROM candidate_emails WHERE session_id=:sid
        AND status IN ('DRAFT','QUEUED','SENDING','FAILED','UNKNOWN') GROUP BY status
    """),
        {'sid': sid},
    )
    return options_for(snapshot, sid, dict(rows.all()))
