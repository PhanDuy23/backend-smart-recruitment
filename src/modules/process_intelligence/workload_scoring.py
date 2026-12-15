"""Deterministic workload scoring and whole-session allocation."""

from fractions import Fraction

WEIGHTS = {'sessions': 20, 'waiting_cvs': 40, 'sla_pressure': 30, 'missing': 10}
THRESHOLDS = {
    'source_score': 70,
    'receiver_score': 40,
    'score_gap': 30,
    'raw_gap': {'sessions': 2, 'waiting_cvs': 5, 'sla_pressure': 2, 'missing': 3},
}


def criteria(row: dict) -> dict:
    return {
        'sessions': row['sessions'],
        'waiting_cvs': sum(row['queues'].values()),
        'sla_pressure': row['near'] + row['overdue'],
        'missing': row['missing'],
    }


def bounds_for(rows: list[dict]) -> dict:
    return (
        {
            key: (min(row[key] for row in rows), max(row[key] for row in rows))
            for key in WEIGHTS
        }
        if rows
        else {}
    )


def score(values: dict, bounds: dict) -> Fraction:
    result = Fraction()
    for key, weight in WEIGHTS.items():
        lower, upper = bounds[key]
        if lower != upper:
            # Same baseline for all scenarios, including out-of-range values.
            result += weight * Fraction(values[key] - lower, upper - lower)
    return result


def qualifies(source: dict, receiver: dict, high: Fraction, low: Fraction) -> bool:
    return (
        high >= THRESHOLDS['source_score']
        and low <= THRESHOLDS['receiver_score']
        and high - low >= THRESHOLDS['score_gap']
        and source['sla_pressure'] > 0
        and any(
            source[key] - receiver[key] >= limit
            for key, limit in THRESHOLDS['raw_gap'].items()
        )
    )


def points(value: Fraction | None) -> float | None:
    return round(float(value), 4) if value is not None else None
