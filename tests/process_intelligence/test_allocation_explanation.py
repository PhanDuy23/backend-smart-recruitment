"""I07 input copied in full from phase1/results/example_scenario.json."""

import json
import os
from datetime import UTC, datetime, timedelta
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import pytest

from modules.process_intelligence.coordination import (
    Allocation,
    improvement_percent,
    shift,
)
from modules.process_intelligence.operations import STAGES
from modules.process_intelligence.workload_scoring import criteria, points
from modules.recruitment_sessions.progress import deadline_status
from tests.process_intelligence.test_coordination import seed_handoff
from tests.process_intelligence.test_operations import PATH, isolated_client, uid
from tests.process_intelligence.test_workload_scoring import session, staff


def i07():
    fixture = json.loads(
        Path(__file__).with_name('i07.json').read_text(encoding='utf8')
    )
    assert tuple(fixture['stages']) == STAGES
    assert len(fixture['sessions']) == 12
    group = {}
    for name in fixture['people']:
        person = staff(ord(name), 0, 0, 0, 0)
        person['fullname'] = name
        group[name] = person
    now = datetime(2026, 12, 17, tzinfo=UTC)
    rows, mail = [], {}
    for s in fixture['sessions']:
        person = group[s['owner']]
        missing = s['target'] - s['accepted']
        due = now + timedelta(seconds=s['remaining_s'])
        row = {
            'id': uid(1000 + s['sid']),
            'assigned_hr_id': person['id'],
            'queues': dict(zip(STAGES, s['q'], strict=True)),
            'sla_due_at': due,
            'deadline': deadline_status(due, now, missing),
            'headcount': s['target'],
            'accepted': s['accepted'],
            'missing': missing,
            'unknown': s['unknown'],
            'unmatched': s['unmatched'],
        }
        rows.append(row)
        person.update(shift(person, row, 1))
        if s['mail']:
            mail[row['id']] = s['mail']
    return Allocation({'staff': list(group.values()), 'sessions': rows}), mail


def totals(rows):
    return (
        sum(r['sessions'] for r in rows),
        sum(r['missing'] for r in rows),
        *(sum(r['queues'][k] for r in rows) for k in STAGES),
    )


def test_i07_global_comparison():
    engine, mail = i07()
    assert [list(v.values()) for v in engine.values.values()] == [
        [6, 45, 2, 11],
        [3, 25, 1, 5],
        [2, 15, 0, 3],
        [1, 5, 0, 1],
    ]
    assert list(engine.scores.values()) == [100, 47, 16, 0]
    with patch.object(engine, 'candidate', wraps=engine.candidate) as visit:
        report = engine.recommendations(mail)
        assert visit.call_count == 36
    assert report['eligible_count'] == 10
    top = report['recommendations']
    assert [
        (
            r['session_id'].int - 1000,
            chr(r['source_hr_id'].int),
            chr(r['id'].int),
            r['improvement'],
        )
        for r in top
    ] == [(2, 'A', 'D', 50), (1, 'A', 'D', 43), (2, 'A', 'C', 34)]
    first = top[0]
    assert (report['spread_before'], first['spread_after']) == (100, 50)
    e = first['explanation']
    assert e['improvement_percent'] == 50
    assert e['contributions'] == {
        'sessions': 4,
        'waiting_cvs': 12,
        'sla_pressure': 15,
        'missing': 3,
    }
    assert sum(e['contributions'].values()) == e['source_reduction'] == 34
    assert e['source_after'] == {
        'sessions': 5,
        'waiting_cvs': 33,
        'sla_pressure': 1,
        'missing': 8,
    }
    assert e['score_gap'] == 100
    assert set(e['met']) == set(engine.bounds)
    assert e['group_before'] == {
        'sessions': 5,
        'waiting_cvs': 40,
        'missing': 10,
        'sla_pressure': 2,
    }
    assert e['group_after'] == {
        'sessions': 3,
        'waiting_cvs': 18,
        'missing': 5,
        'sla_pressure': 1,
    }
    assert (first['source_after_score'], first['after']['score']) == (66, 34)
    before = list(engine.staff.values())
    for r in top:
        plan = engine.preview(r['session_id'], mail.get(r['session_id'], {}))
        receiver = next(c for c in plan['choices'] if c['id'] == r['id'])
        assert receiver['after'] == r['after']
        assert receiver['improvement'] == r['improvement']
        updates = {r['source_hr_id']: plan['after_source'], r['id']: receiver['after']}
        after = [{**hr, **updates.get(hr['id'], {})} for hr in before]
        assert totals(before) == totals(after)
        if r['rank'] == 1:
            assert [
                updates[h['id']]['score']
                if h['id'] in updates
                else engine.scores[h['id']]
                for h in before
            ] == [66, 47, 16, 34]
            assert [
                criteria(r['after'])[k] - criteria(r['before'])[k]
                for k in engine.bounds
            ] == [1, 12, 1, 3]
            refit = Allocation(
                {
                    'staff': after,
                    'sessions': [
                        {**s, 'assigned_hr_id': r['id']}
                        if s['id'] == r['session_id']
                        else s
                        for s in engine.sessions.values()
                    ],
                }
            )
            assert [points(x) for x in refit.scores.values()] == [
                100,
                62.8889,
                0,
                36.4444,
            ]
            assert refit.spread == 100


def test_tradeoff_equal_bounds_and_zero_spread():
    engine = Allocation(
        {
            'staff': [staff(1, 6, 50, 1, 2), staff(2, 1, 10, 0, 2)],
            'sessions': [session(11, 1, 12, 1)],
        }
    )
    best = engine.recommendations({})['recommendations'][0]
    e = best['explanation']
    assert best['improvement'] > 0
    assert e['contributions']['missing'] == 0
    assert e['group_before']['missing'] == 0
    assert e['group_after']['missing'] == 2
    assert improvement_percent(Fraction(0), Fraction(0)) is None


def test_break_exact_ties_but_not_equal_display_values():
    people = [staff(1, 6, 10000000, 2, 12), staff(2, 0, 0, 0, 0)]
    items = [session(i, 1, q, 1) for i, q in [(11, 1000), (12, 1001), (13, 1001)]]
    top = Allocation({'staff': people, 'sessions': items}).recommendations({})[
        'recommendations'
    ]
    assert [r['session_id'] for r in top] == [uid(12), uid(13), uid(11)]
    assert len({r['improvement'] for r in top}) == 1
    assert top[0]['explanation']['ties'] == [{'rank': 2, 'criterion': 'session_id'}]
    assert not top[2]['explanation']['ties']


def test_global_ranking_does_not_reserve_a_place_per_source():
    people = [staff(1, 6, 50, 2, 12), staff(2, 5, 42, 2, 10), staff(3, 0, 0, 0, 0)]
    items = [session(i, 1, 8, 2) for i in (11, 12, 13)] + [session(14, 2, 2, 1)]
    engine = Allocation({'staff': people, 'sessions': items})
    assert any(c['suggested'] for c in engine.choices(items[-1], {}))
    result = engine.recommendations({})
    assert result['eligible_count'] == 4
    assert [r['source_hr_id'] for r in result['recommendations']] == [uid(1)] * 3


@pytest.mark.parametrize('status', ['DRAFT', 'QUEUED', 'FAILED', 'SENDING', 'UNKNOWN'])
@pytest.mark.skipif(
    os.getenv('PI_SYNTHETIC_TEST') != '1', reason='local test database only'
)
def test_context_and_email_rules(status):
    with isolated_client(lambda db: seed_handoff(db, status)) as client:
        snap = client.get(PATH).json()['data']
        plan = client.get(f'{PATH}/{uid(14)}/handoff').json()['data']
        assert snap['context_id'] == plan['context_id']
        choice = plan['choices'][0]
        assert choice['confirmable'] == (status not in ('SENDING', 'UNKNOWN'))
        assert choice['review']['pending_mail'] == {status: 1}
        assert client.post(
            '/api/v1/recruitment-sessions',
            json={'jd_id': str(uid(16)), 'assigned_hr_id': str(uid(2))},
        ).status_code in (200, 201)
        refreshed = client.get(f'{PATH}/{uid(14)}/handoff').json()['data']
        assert refreshed['context_id'] != snap['context_id']
