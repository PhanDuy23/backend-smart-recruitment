"""Whole-session handoff arithmetic for the current HR Manager portfolio."""

import hashlib
import json
from collections import defaultdict
from fractions import Fraction
from uuid import UUID

from sqlactive import DBConnection
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.process_intelligence.operations import read_operations
from modules.process_intelligence.workload_scoring import (
    THRESHOLDS,
    WEIGHTS,
    bounds_for,
    criteria,
    points,
    qualifies,
    score,
)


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


def incomplete(row: dict) -> bool:
    return bool(row['unknown'] or row['unmatched'])


def context_id(snapshot: dict, mail: dict) -> str:
    """Compare decision inputs across requests, not their wall-clock timestamps."""
    material = [
        WEIGHTS,
        THRESHOLDS,
        snapshot['staff'],
        [(row, mail.get(row['id'], {})) for row in snapshot['sessions']],
    ]
    return hashlib.sha256(
        json.dumps(material, sort_keys=True, default=str).encode()
    ).hexdigest()


def group_metrics(values: dict) -> dict:
    result = {}
    for key in WEIGHTS:
        column = [row[key] for row in values.values()]
        result[key] = (
            max(column) if key == 'sla_pressure' else max(column) - min(column)
        )
    return result


def improvement_percent(gain: Fraction, spread: Fraction) -> float | None:
    return points(100 * gain / spread) if spread else None


def global_key(row: dict) -> tuple:
    return (*rank_key(row), row['session_id'], row['id'])


def tie_reason(first: dict, second: dict) -> str | None:
    if first['_gain'] != second['_gain']:
        return None
    # The first three keys are equal for two eligible options with equal exact gain.
    fields = (
        'overdue',
        'sla_pressure',
        'interviews',
        'offers',
        'mail',
        'waiting_cvs',
        'sessions',
        'session_id',
        'target_hr_id',
    )
    return next(
        (
            name
            for name, a, b in zip(
                fields, global_key(first)[3:], global_key(second)[3:], strict=True
            )
            if a != b
        ),
        None,
    )


class Allocation:
    def __init__(self, snapshot: dict) -> None:
        self.staff = {row['id']: row for row in snapshot['staff']}
        self.sessions = {row['id']: row for row in snapshot['sessions']}
        self.values = {key: criteria(row) for key, row in self.staff.items()}
        self.bounds = bounds_for(list(self.values.values()))
        self.scores = (
            {}
            if any(incomplete(row) for row in self.staff.values())
            else {key: score(value, self.bounds) for key, value in self.values.items()}
        )
        ordered = sorted(self.scores, key=self.scores.__getitem__)
        # After replacing two scores, both unchanged extremes are in this set.
        self.extreme_ids = set(ordered[:3] + ordered[-3:])
        self.spread = (
            self.scores[ordered[-1]] - self.scores[ordered[0]] if ordered else None
        )

    def report_profile(self, row: dict, value: Fraction | None) -> dict:
        return {**profile(row), 'score': points(value)}

    def candidate(
        self, session: dict, source: dict | None, hr: dict, mail: dict
    ) -> dict:
        after = shift(hr, session, 1)
        source_id, receiver_id = session['assigned_hr_id'], hr['id']
        gain = spread_after = after_score = source_after_score = None
        meets_rules = False
        blockers = []
        if incomplete(session):
            blockers.append('incomplete_session_data')
        if mail.get('SENDING') or mail.get('UNKNOWN'):
            blockers.append('unresolved_outbound_email')
        if self.scores and not incomplete(after):
            after_score = score(criteria(after), self.bounds)
        if source is not None and after_score is not None:
            source_after_score = score(
                criteria(shift(source, session, -1)), self.bounds
            )
            after_scores = [
                self.scores[key]
                for key in self.extreme_ids
                if key not in (source_id, receiver_id)
            ] + [after_score, source_after_score]
            spread_after = max(after_scores) - min(after_scores)
            gain = self.spread - spread_after
            meets_rules = (
                gain > 0
                and qualifies(
                    self.values[source_id],
                    self.values[receiver_id],
                    self.scores[source_id],
                    self.scores[receiver_id],
                )
                and criteria(after)['sla_pressure']
                <= max(
                    self.values[source_id]['sla_pressure'],
                    self.values[receiver_id]['sla_pressure'],
                )
            )
        queues = session['queues']
        return {
            'id': receiver_id,
            'name': hr['fullname'],
            'before': self.report_profile(hr, self.scores.get(receiver_id)),
            'after': self.report_profile(after, after_score),
            'source_after_score': points(source_after_score),
            'suggested': not blockers
            and (meets_rules or (source is None and not incomplete(hr))),
            'confirmable': not blockers,
            'blockers': blockers,
            'spread_after': points(spread_after),
            'improvement': points(gain),
            'review': {
                'interviews': queues['interview'],
                'offers': queues['offer'] + queues['reply'],
                'pending_mail': mail,
            },
            '_gain': gain,
        }

    def choices(self, session: dict, mail: dict) -> list[dict]:
        source = self.staff.get(session['assigned_hr_id'])
        return [
            self.candidate(session, source, receiver, mail)
            for receiver in self.staff.values()
            if receiver is not source
        ]

    def preview(self, sid: UUID, mail: dict, *, context: str = '') -> dict | None:
        session = self.sessions.get(sid)
        if session is None:
            return None
        source = self.staff.get(session['assigned_hr_id'])
        choices = self.choices(session, mail)
        choices.sort(key=lambda row: (*rank_key(row), row['id']))
        # Bind each recipient's version to the entire ranking, including other sessions' mail.
        material = [WEIGHTS, THRESHOLDS, session, list(self.staff.values()), mail, context]
        fingerprint = hashlib.sha256(
            json.dumps(material, sort_keys=True, default=str).encode()
        )
        for choice in choices:
            choice.pop('_gain')
            version = fingerprint.copy()
            version.update(choice['id'].bytes)
            choice['version'] = version.hexdigest()
        after = shift(source, session, -1) if source else None
        return {
            'session': session,
            'pending_mail': mail,
            'source': self.report_profile(source, self.scores.get(source['id']))
            if source
            else None,
            'after_source': self.report_profile(
                after, score(criteria(after), self.bounds) if self.scores else None
            )
            if after is not None
            else None,
            'spread_before': points(self.spread),
            'recommendation': (
                'review_assignment'
                if source is None
                else 'review_transfer'
                if any(c['suggested'] for c in choices)
                else 'insufficient_data'
                if self.spread is None
                else 'keep_assignment'
            ),
            'choices': choices,
        }

    def explain(self, row: dict) -> dict:
        source, target = row['source_hr_id'], row['id']
        session = self.sessions[row['session_id']]
        before = self.values[source]
        after = {
            **self.values,
            source: criteria(shift(self.staff[source], session, -1)),
            target: criteria(row['after']),
        }
        contributions = {}
        for key, weight in WEIGHTS.items():
            low, high = self.bounds[key]
            contributions[key] = (
                weight * Fraction(before[key] - after[source][key], high - low)
                if low != high
                else Fraction()
            )
        gaps = {k: before[k] - self.values[target][k] for k in WEIGHTS}
        return {
            'score_gap': points(self.scores[source] - self.scores[target]),
            'raw_gaps': gaps,
            'met': [
                k for k, limit in THRESHOLDS['raw_gap'].items() if gaps[k] >= limit
            ],
            'pressure_limit': max(
                before['sla_pressure'], self.values[target]['sla_pressure']
            ),
            'source_reduction': points(sum(contributions.values(), Fraction())),
            'contributions': {k: points(n) for k, n in contributions.items()},
            'source_after': after[source],
            'group_before': group_metrics(self.values),
            'group_after': group_metrics(after),
            'improvement_percent': improvement_percent(row['_gain'], self.spread),
        }

    def recommendations(self, mail_by_session: dict) -> dict:
        ranked = []
        if self.scores:
            for sid, session in self.sessions.items():
                source_id = session['assigned_hr_id']
                if source_id not in self.staff:
                    continue
                ranked.extend(
                    {**choice, 'session_id': sid, 'source_hr_id': source_id}
                    for choice in self.choices(session, mail_by_session.get(sid, {}))
                    if choice['suggested']
                )
        ranked.sort(key=global_key)
        for index, item in enumerate(ranked[:3]):
            explanation = self.explain(item)
            # Explain exact ties among the displayed alternatives only.
            explanation['ties'] = [
                {'rank': i + 1, 'criterion': reason}
                for i, peer in enumerate(ranked[:3])
                if i != index and (reason := tie_reason(item, peer))
            ]
            item['explanation'] = explanation
        for rank, item in enumerate(ranked, 1):
            item['rank'] = rank
            item.pop('_gain')
        return {
            'status': (
                'insufficient_data'
                if self.staff and not self.scores
                else 'review_transfer'
                if ranked
                else 'keep_assignment'
            ),
            'weights': WEIGHTS,
            'thresholds': THRESHOLDS,
            'bounds': self.bounds if self.scores else {},
            'spread_before': points(self.spread),
            'eligible_count': len(ranked),
            'recommendations': ranked[:3],
        }


def rank_key(choice: dict) -> tuple:
    after, review = choice['after'], choice['review']
    return (
        not choice['confirmable'],
        not choice['suggested'],
        -(choice['_gain'] or 0),
        after['overdue'],
        after['near'] + after['overdue'],
        review['interviews'],
        review['offers'],
        sum(review['pending_mail'].values()),
        criteria(after)['waiting_cvs'],
        after['sessions'],
    )


async def pending_mail(db: AsyncSession) -> dict:
    rows = await db.execute(
        text("""
        SELECT e.session_id, e.status, count(*)
        FROM candidate_emails e JOIN recruitment_sessions s ON s.id=e.session_id
        WHERE s.status='OPEN'
          AND e.status IN ('DRAFT','QUEUED','SENDING','FAILED','UNKNOWN')
        GROUP BY e.session_id, e.status
        """)
    )
    result = defaultdict(dict)
    for session_id, status, count in rows:
        result[session_id][status] = count
    return result


async def operations_snapshot(conn: DBConnection) -> dict:
    async with conn.async_sessionmaker() as db:
        await db.execute(
            text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        )
        snapshot = await read_operations(db)
        mail = await pending_mail(db)
    snapshot['context_id'] = context_id(snapshot, mail)
    allocation = Allocation(snapshot)
    analysis = allocation.recommendations(mail)
    transfer_sessions = {row['session_id'] for row in analysis['recommendations']}
    for row in snapshot['sessions']:
        row['allocation_recommended'] = row['id'] in transfer_sessions
    snapshot['alerts'] = [
        row
        for row in snapshot['sessions']
        if row['deadline'] or row['needs_hr'] or row['allocation_recommended']
    ]

    def new_session_order(hr: dict) -> tuple:
        return (
            incomplete(hr),
            hr['near'] + hr['overdue'],
            criteria(hr)['waiting_cvs'],
            hr['sessions'],
        )

    ranked = sorted(snapshot['staff'], key=new_session_order)
    snapshot['new_session_candidates'] = [
        hr['id']
        for hr in ranked
        if not incomplete(hr) and new_session_order(hr) == new_session_order(ranked[0])
    ]
    for hr in snapshot['staff']:
        hr['score'] = points(allocation.scores.get(hr['id']))
    return {**snapshot, 'allocation': analysis}


async def read_handoff(
    db: AsyncSession, sid: UUID, *, confirm_target: UUID | None = None
) -> dict | None:
    snapshot = await read_operations(db)
    mail = await pending_mail(db)
    allocation = Allocation(snapshot)
    if confirm_target is not None:
        # The preview also lists alternatives outside the global recommendations.
        # Recompute eligibility using the same transaction as the reassignment.
        top = allocation.recommendations(mail)['recommendations']
        if not any(
            row['session_id'] == sid
            and row['id'] == confirm_target
            and row['source_hr_id'] != confirm_target
            and row['confirmable']
            and not row['blockers']
            for row in top
        ):
            return None
    context = context_id(snapshot, mail)
    result = allocation.preview(sid, mail.get(sid, {}), context=context)
    if result is not None:
        result['context_id'] = context
    return result
