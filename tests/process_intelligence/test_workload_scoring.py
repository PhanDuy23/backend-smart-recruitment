"""Deterministic checks for the design example and allocation edge cases."""

from fractions import Fraction
from uuid import UUID

import pytest

from modules.process_intelligence.coordination import Allocation
from modules.process_intelligence.operations import STAGES
from modules.process_intelligence.workload_scoring import (
    bounds_for,
    criteria,
    qualifies,
    score,
)


def staff(i, sessions, waiting, pressure, missing):
    return {
        'id': UUID(int=i),
        'fullname': str(i),
        'sessions': sessions,
        'queues': {**dict.fromkeys(STAGES, 0), 'screen': waiting},
        'near': pressure,
        'overdue': 0,
        'missing': missing,
        'unknown': 0,
        'unmatched': 0,
    }


def session(i, owner, waiting, missing, *, deadline=None):
    return {
        'id': UUID(int=i),
        'assigned_hr_id': UUID(int=owner),
        'queues': {**dict.fromkeys(STAGES, 0), 'screen': waiting},
        'deadline': deadline,
        'missing': missing,
        'unknown': 0,
        'unmatched': 0,
    }


def test_design_weights_and_objective():
    a, b, c = staff(1, 4, 65, 2, 8), staff(2, 3, 32, 1, 5), staff(3, 1, 8, 0, 2)
    item = session(10, 1, 12, 2)
    engine = Allocation({'staff': [a, b, c], 'sessions': [item]})
    assert engine.scores == {a['id']: 100, b['id']: Fraction(2860, 57), c['id']: 0}
    preview = engine.preview(item['id'], {})
    assert preview['spread_before'] == 100
    best, alternative = preview['choices']
    assert best['id'] == c['id']
    assert best['after']['score'] == 18.4211
    assert preview['after_source']['score'] == 81.5789
    assert best['improvement'] == 36.8421
    assert best['spread_after'] == 63.1579
    assert best['suggested']
    assert alternative['improvement'] == 18.4211
    assert not alternative['suggested']  # B is above the receiver threshold.


def test_exact_thresholds_and_raw_gap():
    a, b = criteria(staff(1, 2, 8, 1, 2)), criteria(staff(2, 1, 3, 0, 1))
    assert qualifies(a, b, Fraction(70), Fraction(40))
    assert not qualifies(a, b, Fraction(699, 10), Fraction(39))
    assert not qualifies(a, b, Fraction(71), Fraction(401, 10))
    assert not qualifies({**a, 'sla_pressure': 0}, b, Fraction(75), Fraction(0))
    small = {**a, 'waiting_cvs': 4}
    assert not qualifies(small, b, Fraction(100), Fraction(0))


def test_fixed_bounds_extrapolate_and_equal_criteria_remain_zero():
    a, b = criteria(staff(1, 2, 8, 1, 2)), criteria(staff(2, 1, 3, 0, 2))
    bounds = bounds_for([a, b])
    assert score(a, bounds) == 90  # Equal headcounts contribute zero.
    assert score({**a, 'missing': 3, 'waiting_cvs': 13}, bounds) == 130
    assert score({**b, 'missing': 1, 'waiting_cvs': 0}, bounds) == -24
    assert score(a, bounds_for([a, a])) == 0


def test_keep_when_move_only_reverses_the_workload():
    a, b = staff(1, 1, 8, 1, 2), staff(2, 0, 0, 0, 0)
    item = session(10, 1, 8, 2, deadline='near')
    engine = Allocation({'staff': [a, b], 'sessions': [item]})
    assert engine.recommendations({})['status'] == 'keep_assignment'
    preview = engine.preview(item['id'], {})
    assert preview['recommendation'] == 'keep_assignment'
    assert preview['choices'][0]['improvement'] == 0
    assert not preview['choices'][0]['suggested']


def test_exhaustive_search_uses_whole_group_and_stable_ranking():
    rows = [
        staff(1, 4, 65, 2, 8),
        staff(2, 3, 32, 1, 5),
        staff(3, 1, 8, 0, 2),
        staff(4, 1, 8, 0, 2),
    ]
    items = [session(10, 1, 12, 2), session(11, 1, 20, 2)]
    first = Allocation({'staff': rows, 'sessions': items}).recommendations({})
    other = Allocation({'staff': rows[::-1], 'sessions': items[::-1]}).recommendations(
        {}
    )
    assert first == other
    assert len(first['recommendations']) == 3
    top = first['recommendations'][0]
    assert top['session_id'] == items[1]['id']
    assert top['id'] == rows[2]['id']
    # The untouched fourth HR stays at zero and still anchors the portfolio spread.
    assert top['spread_after'] == top['source_after_score']
    assert [row['rank'] for row in first['recommendations']] == [1, 2, 3]


def test_missing_workload_and_empty_portfolio():
    a, b = staff(1, 4, 65, 2, 8), staff(2, 1, 8, 0, 2)
    b['unmatched'] = 1
    item = session(10, 1, 12, 2)
    engine = Allocation({'staff': [a, b], 'sessions': [item]})
    assert engine.recommendations({})['status'] == 'insufficient_data'
    choice = engine.preview(item['id'], {})['choices'][0]
    assert choice['improvement'] is None
    assert choice['after']['score'] is None
    assert not choice['suggested']
    empty = Allocation({'staff': [], 'sessions': []}).recommendations({})
    assert empty['status'] == 'keep_assignment'
    assert empty['spread_before'] is None


def test_keep_when_transfer_would_concentrate_sla_pressure():
    rows = [staff(1, 4, 65, 1, 8), staff(2, 1, 8, 1, 2)]
    item = session(10, 1, 12, 2, deadline='near')
    engine = Allocation({'staff': rows, 'sessions': [item]})
    choice = engine.preview(item['id'], {})['choices'][0]
    assert choice['improvement'] > 0
    assert not choice['suggested']
    assert engine.recommendations({})['status'] == 'keep_assignment'


@pytest.mark.parametrize('count', [0, 1, 2, 3, 5])
def test_top_three_after_global_ranking(count):
    rows = [staff(1, 6, 65, 2, 10), staff(2, 1, 8, 0, 2)]
    # Later sessions move more waiting CVs and achieve a greater improvement.
    items = [session(10 + i, 1, 3 + i, 1) for i in range(count)]
    engine = Allocation({'staff': rows, 'sessions': items})
    assert all(engine.preview(item['id'], {})['choices'][0]['suggested'] for item in items)
    result = engine.recommendations({})['recommendations']
    assert [r['session_id'] for r in result] == [s['id'] for s in reversed(items)][:3]
    assert [r['rank'] for r in result] == list(range(1, min(count, 3) + 1))
