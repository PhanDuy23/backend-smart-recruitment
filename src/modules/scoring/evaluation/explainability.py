"""Consistency checks between ScoringResult reasons and structured penalty/disqualify data."""

from __future__ import annotations

from modules.scoring.domain.models import ScoringResult


def audit_scoring_explainability(result: ScoringResult) -> list[str]:
    """Return human-readable violation messages; empty list = pass."""
    issues: list[str] = []
    penalty = result.penalty
    text = result.reasons.penalty or ''

    if penalty.total == 0 and '(-' in text:
        issues.append('penalty reason mentions deductions but penalty.total is 0')

    if penalty.total > 0 and result.reasons.penalty == 'Không có điểm phạt.':
        issues.append('penalty.total > 0 but reason says no penalty')

    for skill in penalty.missing_must_have_skills:
        if penalty.missing_must_have_penalty > 0 and skill.lower() not in text.lower():
            issues.append(f'penalty reason omits missing must-have skill: {skill}')

    if result.disqualified:
        if result.final_score != 0.0:
            issues.append('disqualified but final_score is not 0')
        for reason in result.disqualification_reasons:
            if reason and reason not in text:
                issues.append(f'disqualification reason not reflected in penalty text: {reason}')

    if not 0.0 <= result.final_score <= 100.0:
        issues.append(f'final_score {result.final_score} outside [0, 100]')

    return issues