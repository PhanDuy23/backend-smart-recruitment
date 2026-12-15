"""Pipeline invariants — deterministic rule-based scoring (no LLM)."""

from uuid import uuid4

import pytest

from modules.scoring.application.context_builder import build_cv_context, build_jd_context
from modules.scoring.application.scorers.penalty_calculator import PenaltyCalculator
from modules.scoring.domain.constants import (
    EXP_RANGE_PENALTY_THRESHOLD_MONTHS,
    PENALTY_MAX_TOTAL,
)
from modules.scoring.domain.models import ScoringInput
from tests.cv.scoring_test import _make_service


JD_ID = uuid4()
CV_ID = uuid4()


def _jd(**kwargs):
    defaults = dict(
        jd_id=JD_ID,
        level='MIDDLE',
        must_have_skills=[],
        nice_to_have_skills=[],
        min_experience_months=None,
        max_experience_months=None,
        domains=[],
        technical_focus=[],
        required_degree='none',
        preferred_majors=[],
        education_is_strict=False,
        languages=[],
        cert_required=[],
        cert_preferred=[],
    )
    return build_jd_context(**{**defaults, **kwargs})


def _cv(**kwargs):
    defaults = dict(
        cv_id=CV_ID,
        proven_skills=[],
        declared_skills=[],
        work_experiences=[],
        projects=[],
        total_months_of_experience=0,
        educations=[],
        languages=[],
        certificates=[],
        all_domains=[],
        all_technical_focus=[],
    )
    return build_cv_context(**{**defaults, **kwargs})


def test_score_is_idempotent() -> None:
    service = _make_service()
    payload = ScoringInput(jd=_jd(), cv=_cv(proven_skills=[{'canonical': 'python', 'total_months_used': 12}]))
    first = service.score(payload)
    second = service.score(payload)
    assert first.final_score == second.final_score
    assert first.component_scores == second.component_scores


def test_final_score_within_bounds() -> None:
    service = _make_service()
    result = service.score(
        ScoringInput(
            jd=_jd(must_have_skills=[{'canonical': 'go', 'min_proficiency': None}], min_experience_months=60),
            cv=_cv(job_hopping_detected=True, keyword_stuffing_ratio=0.95, total_months_of_experience=0),
        )
    )
    assert 0.0 <= result.final_score <= 100.0


def test_disqualified_implies_zero_score() -> None:
    service = _make_service()
    result = service.score(
        ScoringInput(
            jd=_jd(required_degree='master', education_is_strict=True),
            cv=_cv(educations=[{'degree': 'bachelor'}]),
        )
    )
    assert result.disqualified
    assert result.final_score == 0.0


def test_applied_penalty_capped() -> None:
    service = _make_service()
    jd = _jd(
        must_have_skills=[{'canonical': f's{i}', 'min_proficiency': None} for i in range(12)],
        min_experience_months=48,
    )
    cv = _cv(total_months_of_experience=0, job_hopping_detected=True, keyword_stuffing_ratio=0.9)
    result = service.score(ScoringInput(jd=jd, cv=cv))
    assert result.weighted_sum - result.final_score <= PENALTY_MAX_TOTAL + 0.01


@pytest.mark.parametrize(
    ('months', 'expected_penalty'),
    [
        (24, 0.0),
        (24 - EXP_RANGE_PENALTY_THRESHOLD_MONTHS, 0.0),
        (24 - EXP_RANGE_PENALTY_THRESHOLD_MONTHS - 1, 1.0),
    ],
)
def test_exp_min_boundary_penalty(months: int, expected_penalty: float) -> None:
    calc = PenaltyCalculator()
    detail = calc.calculate(
        _cv(total_months_of_experience=months),
        _jd(min_experience_months=24),
    )
    assert detail.exp_range_penalty == expected_penalty