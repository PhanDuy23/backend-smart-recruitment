"""Mining over business activities, independent of CV contents and model services."""

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from datetime import datetime
from itertools import groupby, pairwise
from statistics import median

MIN_OPEN_CASES = 3
MIN_COMPLETED_VISITS = 5
COHORT_DAYS = 14
MIN_PEERS = 3
MIN_INTAKES = 3
ANOMALY_Z = 3.5

# Approved recording paths for the intake/screening and offer sub-processes.
# Interview bookings and emails can happen independently. Do not impose an order.
TRANSITIONS = {
    'import': [('start', 'review')],
    'accept': [('review', 'screen')],
    'reject': [('review', 'end')],
    'screening_passed': [
        ('screen', 'passed'),
        ('failed', 'passed'),
        ('passed', 'passed'),
    ],
    'screening_rejected': [
        ('screen', 'failed'),
        ('passed', 'failed'),
        ('failed', 'failed'),
    ],
    'PENDING_OFFER': [('start', 'draft')],
    'OFFER_SET': [('draft', 'prepared')],
    'OFFER_SENT': [('prepared', 'sent')],
    'ACCEPTED': [('sent', 'end')],
    'REJECTED': [('sent', 'end')],
    'CANCELLED': [('draft', 'end'), ('prepared', 'end'), ('sent', 'end')],
}
METRICS = {
    'wait_hours': 'Giờ giữa hai hoạt động quan sát liền kề trong cùng hồ sơ',
    'age_hours': 'Giờ từ lúc vào bước tiếp nhận hoặc sàng lọc còn mở đến lúc chốt',
    'frequency': 'Số lần chuyển tiếp quan sát được',
    'coverage': 'Hồ sơ có chuỗi xác định thứ tự / số hồ sơ hiện hữu trong phiên',
    'benchmark': 'Trung vị độ trễ nhập → tiếp nhận trong 14 ngày đầu, theo phiên cùng JD',
    'bottleneck': 'Tuổi chờ trung vị của ít nhất 3 hồ sơ vượt P90 của ít nhất 5 lượt đã qua cùng bước trong phiên',
}


def distribution(values: Sequence[float]) -> dict | None:
    if not values:
        return None
    data = sorted(values)

    def percentile(p: float) -> float:
        index = (len(data) - 1) * p
        lo = int(index)
        return data[lo] + (data[min(lo + 1, len(data) - 1)] - data[lo]) * (index - lo)

    mid = median(data)
    return {
        'n': len(data),
        'median': mid,
        'p90': percentile(0.9),
        'iqr': percentile(0.75) - percentile(0.25),
        'mad': median(abs(x - mid) for x in data),
    }


def label(event: Mapping) -> str | None:
    name, facts = event['activity'], event['facts']
    if name == 'application.imported':
        return 'import'
    if name == 'application.intake_action':
        return facts.get('action')
    if name == 'offer.status':
        return facts.get('after')
    if name == 'offer.created' and event.get('origin') == 'backfill':
        return name
    if name == 'application.status':
        return (
            facts.get('after')
            if facts.get('after')
            in {'INTERVIEW_FAILED', 'INTERVIEW_PASSED', 'ARCHIVED'}
            else None
        )
    if name.startswith('interview.') or name == 'email.sent':
        return name
    return None


def check_transitions(events: list[dict], activities: set[str]) -> tuple[str, list[dict]]:
    """Track reachable states and report missing transitions."""
    marking = Counter({'start': 1})
    last = 'start'
    issues = []
    for event in events:
        activity = event['label']
        if activity not in activities:
            continue
        choices = TRANSITIONS[activity]
        transition = next(((src, dest) for src, dest in choices if marking[src]), None)
        if transition is None:
            issues.append(
                {
                    'event_id': event['id'],
                    'activity': activity,
                    'place': last,
                    'expected_places': [src for src, _ in choices],
                }
            )
            transition = choices[0]
            marking[transition[0]] += 1
        src, last = transition
        marking[src] -= 1
        marking[last] += 1
    return last, issues


INTAKE = {'import', 'accept', 'reject', 'screening_passed', 'screening_rejected'}
OFFER = set(TRANSITIONS) - INTAKE


def _measure_stage(
    case: str,
    events: list[dict],
    kind: str,
    intake: str,
    path: list[str],
    cutoff: datetime,
    visits: dict,
    queues: dict,
    *,
    is_open: bool,
) -> None:
    if kind != 'incomplete':
        for previous, current in pairwise(events):
            pair = (previous['label'], current['label'])
            stage = None
            if pair[0] == 'import' and pair[1] in {'accept', 'reject'}:
                stage = 'review'
            elif pair[0] == 'accept' and pair[1] in {
                'screening_passed',
                'screening_rejected',
            }:
                stage = 'screen'
            elif pair == ('screening_passed', 'interview.schedule_set'):
                stage = 'schedule'
            if stage:
                hours = (
                    current['occurred_at'] - previous['occurred_at']
                ).total_seconds() / 3600
                visits[stage].append((case, previous['id'], current['id'], hours))
    live_prefix = (
        is_open
        and kind == 'prefix'
        and all(e.get('origin', 'live') == 'live' for e in events)
    )
    cv_status = events[-1].get('cv_status')
    if (
        live_prefix
        and cv_status in (None, 'DRAFT', 'ACTIVE')
        and intake in ('review', 'screen')
        and all(p in INTAKE for p in path)
    ):
        enter = events[-1]
        queues[intake].append(
            (
                case,
                enter['id'],
                (cutoff - enter['occurred_at']).total_seconds() / 3600,
            )
        )
    if (
        live_prefix
        and path[-1] == 'screening_passed'
        and cv_status in (None, 'CV_PASSED')
        and not events[-1].get('has_schedule')
    ):
        queues['schedule'].append(
            (
                case,
                events[-1]['id'],
                (cutoff - events[-1]['occurred_at']).total_seconds() / 3600,
            )
        )


def _observe_path(
    case: str, events: list[dict], nodes: dict, edges: dict
) -> tuple[list[str], bool]:
    previous = None
    path = []
    tied = False
    for timestamp, simultaneous in groupby(events, key=lambda e: e['occurred_at']):
        batch = list(simultaneous)
        for event in batch:
            nodes[event['label']].append((case, event['id']))
        path.append(' || '.join(sorted(e['label'] for e in batch)))
        if len(batch) > 1:
            tied = True
            previous = None
            continue
        current = batch[0]
        if previous:
            hours = (timestamp - previous['occurred_at']).total_seconds() / 3600
            edges[(previous['label'], current['label'])].append(
                (case, previous['id'], current['id'], hours)
            )
        previous = current
    return path, tied


def analyze(
    rows: Sequence[Mapping],
    total: int,
    cutoff: datetime,
    opened: datetime,
    *,
    is_open: bool,
) -> dict:
    traces = defaultdict(list)
    for row in rows:
        activity = label(row)
        if activity:
            traces[str(row['cv_id'])].append(dict(row, label=activity))
    edges, nodes, variants, queues = (
        defaultdict(list),
        defaultdict(list),
        defaultdict(list),
        defaultdict(list),
    )
    deviations, benchmark = [], []
    visits = defaultdict(list)
    benchmark_sources = []
    clean = 0
    live_ordered = 0
    for case, events in traces.items():
        events.sort(key=lambda e: (e['occurred_at'], e['id']))
        path, tied = _observe_path(case, events, nodes, edges)
        if tied:
            signature = tuple(path)
            variants[(signature, 'ambiguous')].append(case)
            continue
        clean += 1
        intake, missing = check_transitions(events, INTAKE)
        offer, offer_missing = check_transitions(events, OFFER)
        deviations.extend(dict(case=case, **item) for item in missing + offer_missing)
        terminal = (
            intake == 'end'
            or (intake == 'failed' and path[-1] == 'screening_rejected')
            or offer == 'end'
            or path[-1] in {'INTERVIEW_FAILED', 'ARCHIVED'}
        )
        kind = (
            'incomplete'
            if missing
            or offer_missing
            or path[0] != 'import'
            or ('offer.created' in path and offer == 'start')
            else 'completed'
            if terminal
            else 'prefix'
        )
        variants[(tuple(path), kind)].append(case)
        if kind != 'incomplete' and all(
            e.get('origin', 'live') == 'live' for e in events
        ):
            live_ordered += 1
        _measure_stage(
            case, events, kind, intake, path, cutoff, visits, queues, is_open=is_open
        )
        if (
            path[:2] == ['import', 'accept']
            and opened <= events[0]['occurred_at']
            and (events[1]['occurred_at'] - opened).total_seconds()
            <= COHORT_DAYS * 86400
        ):
            benchmark_sources.append((case, events[0]['id'], events[1]['id']))
            benchmark.append(
                (events[1]['occurred_at'] - events[0]['occurred_at']).total_seconds()
                / 3600
            )
    stages = []
    for stage in sorted(queues.keys() | visits.keys()):
        pending = queues[stage]
        finished = visits[stage]
        age = distribution([v[2] for v in pending])
        elapsed = distribution([v[3] for v in finished])
        supported = (
            len(pending) >= MIN_OPEN_CASES and len(finished) >= MIN_COMPLETED_VISITS
        )
        stages.append(
            {
                'stage': stage,
                'open_age': age,
                'completed_wait': elapsed,
                'bottleneck': age['median'] > elapsed['p90'] if supported else None,
                'open_evidence': pending,
                'completed_evidence': finished,
            }
        )
    return {
        'get_coverage': {
            'total': total,
            'observed': len(traces),
            'ordered': clean,
            'live_ordered': live_ordered,
            'ambiguous': len(traces) - clean,
        },
        'inspect_flow': {
            'stages': stages,
            'nodes': [
                {'name': k, 'count': len(v), 'evidence': v}
                for k, v in sorted(nodes.items())
            ],
            'edges': [
                {
                    'source': k[0],
                    'target': k[1],
                    'frequency': len(v),
                    'cases': len({r[0] for r in v}),
                    'wait_hours': distribution([r[3] for r in v]),
                    'evidence': v,
                }
                for k, v in sorted(edges.items())
            ],
            'queues': [
                {
                    'stage': k,
                    'age_hours': distribution([r[2] for r in v]),
                    'evidence': v,
                }
                for k, v in sorted(queues.items())
                if v
            ],
        },
        'inspect_variants': [
            {'path': k[0], 'kind': k[1], 'count': len(v), 'cases': v}
            for k, v in sorted(variants.items(), key=lambda kv: -len(kv[1]))
        ],
        'deviations': deviations,
        'baseline': distribution(benchmark),
        'baseline_sources': benchmark_sources,
    }


def compare_sessions(items: list[dict], cutoff: datetime) -> None:
    for item in items:
        mature = (cutoff - item['opened']).days >= COHORT_DAYS
        peers = [
            p
            for p in items
            if p is not item
            and p['jd'] == item['jd']
            and p['baseline']
            and p['baseline']['n'] >= MIN_INTAKES
            and (cutoff - p['opened']).days >= COHORT_DAYS
        ]
        stats = distribution([p['baseline']['median'] for p in peers])
        score = None
        method = None
        difference = None
        if (
            mature
            and item['baseline']
            and item['baseline']['n'] >= MIN_INTAKES
            and len(peers) >= MIN_PEERS
        ):
            difference = item['baseline']['median'] - stats['median']
            if stats['mad'] > 0:
                score, method = 0.6745 * difference / stats['mad'], 'mad'
            elif stats['iqr'] > 0:
                score, method = 1.349 * difference / stats['iqr'], 'iqr'
            else:
                method = 'absolute_difference_only'
        item['comparison'] = {
            'peers': [p['id'] for p in peers],
            'distribution': stats,
            'z': score,
            'method': method,
            'difference_hours': difference,
            'anomaly': abs(score) > ANOMALY_Z if score is not None else None,
        }
