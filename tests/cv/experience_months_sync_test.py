from datetime import UTC, date, datetime
from types import SimpleNamespace

from modules.cv.application.services.experience_months_sync import (
    recompute_experience_stats,
    resolve_total_months_of_experience,
)
from modules.cv.domain.value_objects import ExperienceStats


def test_resolve_prefers_timeline_over_self_report():
    stats = ExperienceStats(
        total_formal_exp_months=18,
        total_internship_months=6,
        avg_tenure_months=9.0,
        domains=(),
        technical_focus=(),
    )
    assert resolve_total_months_of_experience(stats, None) == 24
    assert resolve_total_months_of_experience(stats, 12) == 24


def test_resolve_fallback_self_report_when_no_timeline():
    stats = ExperienceStats(
        total_formal_exp_months=0,
        total_internship_months=0,
        avg_tenure_months=0.0,
        domains=(),
        technical_focus=(),
    )
    assert resolve_total_months_of_experience(stats, 22) == 22
    assert resolve_total_months_of_experience(stats, None) is None


def test_recompute_from_work_dates():
    work = [
        SimpleNamespace(
            company_name='A',
            position='Dev',
            employment_type='FULL_TIME',
            location=None,
            start_date=datetime(2024, 1, 1, tzinfo=UTC),
            end_date=datetime(2025, 7, 1, tzinfo=UTC),
            is_current=False,
            description=None,
            responsibilities=None,
            achievements=None,
            domains=[],
            technical_focus=[],
        ),
    ]
    stats = recompute_experience_stats(
        work,
        [],
        reference_date=datetime(2025, 7, 1, tzinfo=UTC),
    )
    assert stats.total_formal_exp_months >= 18