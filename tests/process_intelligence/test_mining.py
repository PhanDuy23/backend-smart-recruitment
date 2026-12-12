import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from modules.dashboard.api import require_hr_manager
from modules.process_intelligence.mining import (
    analyze,
    compare_sessions,
    distribution,
)
from modules.users.domain.enums import Role

START = datetime(2026, 1, 1, tzinfo=UTC)


def trace(steps, case='fixture'):
    events = []
    for i, (hour, step) in enumerate(steps):
        name = (
            'application.imported'
            if step == 'import'
            else 'offer.status'
            if step.isupper()
            else 'application.intake_action'
        )
        events.append(
            {
                'id': i + 1,
                'cv_id': case,
                'activity': name,
                'occurred_at': START + timedelta(hours=hour),
                'facts': {'action': step, 'after': step},
            }
        )
    return events


def test_variants_replay_and_evidence():
    events = trace([(0, 'import'), (1, 'reject')], 'closed') + trace(
        [(0, 'import'), (1, 'accept')], 'prefix'
    )
    events += trace(
        [
            (0, 'import'),
            (1, 'accept'),
            (2, 'screening_passed'),
            (3, 'screening_rejected'),
            (4, 'screening_passed'),
        ],
        'repeat',
    )
    events += trace([(0, 'OFFER_SENT')], 'missing')
    events += trace([(0, 'import'), (1, 'accept'), (1, 'reject')], 'tied')
    r = analyze(events, 6, START + timedelta(hours=8), START, is_open=True)
    assert r['get_coverage'] == {
        'total': 6,
        'observed': 5,
        'ordered': 4,
        'live_ordered': 3,
        'ambiguous': 1,
    }
    assert [(d['case'], d['activity']) for d in r['deviations']] == [
        ('missing', 'OFFER_SENT')
    ]
    kinds = {v['cases'][0]: v['kind'] for v in r['inspect_variants']}
    assert kinds == {
        'closed': 'completed',
        'prefix': 'prefix',
        'repeat': 'prefix',
        'missing': 'incomplete',
        'tied': 'ambiguous',
    }
    assert next(q for q in r['inspect_flow']['queues'] if q['stage'] == 'screen')[
        'evidence'
    ] == [('prefix', 2, 7)]
    edge = next(
        e
        for e in r['inspect_flow']['edges']
        if (e['source'], e['target']) == ('import', 'accept')
    )
    assert edge['frequency'] == 2
    assert edge['wait_hours']['median'] == 1
    assert all(row[0] != 'tied' for row in edge['evidence'])


def test_benchmark_and_insufficient_data():
    assert distribution([1, 2, 3, 4]) == {
        'n': 4,
        'median': 2.5,
        'p90': 3.7,
        'iqr': 1.5,
        'mad': 1,
    }
    items = [
        {'id': i, 'jd': 'shared', 'opened': START, 'baseline': {'n': 4, 'median': x}}
        for i, x in enumerate([1, 2, 3, 100])
    ]
    compare_sessions(items, START + timedelta(days=14))
    assert items[-1]['comparison']['anomaly']
    assert items[-1]['comparison']['peers'] == [0, 1, 2]
    compare_sessions(items, START + timedelta(days=1))
    assert items[-1]['comparison']['z'] is None
    for entry in items:
        entry['baseline']['median'] = 2
    compare_sessions(items, START + timedelta(days=14))
    assert items[-1]['comparison']['method'] == 'absolute_difference_only'
    assert items[-1]['comparison']['anomaly'] is None


@pytest.mark.parametrize('role', list(Role))
@pytest.mark.asyncio
async def test_role(role):
    user = SimpleNamespace(id=uuid4(), role=role)
    if role == Role.HR_MANAGER:
        assert await require_hr_manager(user) == user
    else:
        with pytest.raises(HTTPException) as exc:
            await require_hr_manager(user)
        assert exc.value.status_code == 403


def test_queue_pressure_has_completed_comparator_and_ignores_old_snapshot():
    events = []
    for n in range(5):
        events.extend(trace([(0, 'import'), (2, 'accept')], f'done-{n}'))
    for n in range(3):
        events.extend(trace([(1, 'import')], f'waiting-{n}'))
    events += [dict(e, origin='backfill') for e in trace([(0, 'import')], 'legacy')]
    events += [dict(e, cv_status='HIRED') for e in trace([(0, 'import')], 'hired')]
    result = analyze(events, 10, START + timedelta(hours=9), START, is_open=True)
    review = next(s for s in result['inspect_flow']['stages'] if s['stage'] == 'review')
    assert review['bottleneck'] is True
    assert review['open_age']['n'] == 3
    assert review['open_age']['median'] == 8
    assert review['completed_wait']['n'] == 5
    assert review['completed_wait']['p90'] == 2
    assert len(review['completed_evidence']) == 5


def test_offer_missing_transition_and_valid_cancellation():
    events = trace([(0, 'import'), (1, 'PENDING_OFFER'), (2, 'CANCELLED')], 'cancel')
    events += trace([(1, 'OFFER_SENT'), (2, 'ACCEPTED')], 'gap')
    result = analyze(events, 2, START + timedelta(days=1), START, is_open=True)
    kinds = {v['cases'][0]: v['kind'] for v in result['inspect_variants']}
    assert kinds == {'cancel': 'completed', 'gap': 'incomplete'}
    assert result['deviations'][0]['event_id'] == 1


def test_linked_portfolio_oracle():
    fixture = json.loads(Path(__file__).with_name('phase2_scenarios.json').read_text())
    cutoff = START + timedelta(hours=fixture['cutoff_hours'])
    sessions = []
    for session in fixture['sessions']:
        events = []
        count = 0
        for scenario in session['traces']:
            for _ in range(scenario['copies']):
                count += 1
                events.extend(trace(scenario['steps'], f'{session["name"]}/{count}'))
        analysis = analyze(events, count, cutoff, START, is_open=True)
        sessions.append(
            dict(id=session['name'], jd=fixture['jd'], opened=START, **analysis)
        )
    compare_sessions(sessions, cutoff)
    target = sessions[-1]
    assert target['comparison']['anomaly'] is True
    assert target['comparison']['peers'] == ['cohort-a', 'cohort-b', 'cohort-c']
    assert target['get_coverage']['ambiguous'] == 1
    assert len(target['deviations']) == 1
    review = next(s for s in target['inspect_flow']['stages'] if s['stage'] == 'review')
    assert review['bottleneck'] is True
    assert review['open_age']['median'] == 312
    assert target['baseline']['median'] == 100
