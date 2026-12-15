"""Run ranking evaluation on a JSON fixture (JD + labeled CV contexts)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from uuid import UUID

from modules.scoring.application.context_builder import build_cv_context, build_jd_context
from modules.scoring.application.scorers.domain_scorer import DomainScorer
from modules.scoring.application.scorers.education_scorer import EducationScorer
from modules.scoring.application.scorers.exp_depth_scorer import ExpDepthScorer
from modules.scoring.application.scorers.hard_filter import HardFilter
from modules.scoring.application.scorers.lang_cert_scorer import LangCertScorer
from modules.scoring.application.scorers.penalty_calculator import PenaltyCalculator
from modules.scoring.application.scorers.tech_skills_scorer import TechSkillsScorer
from modules.scoring.application.scoring_service import ScoringService
from modules.scoring.domain.models import ScoringInput
from modules.scoring.evaluation.explainability import audit_scoring_explainability
from modules.scoring.evaluation.ranking_metrics import (
    kendall_tau,
    mean_reciprocal_rank,
    ndcg_at_k,
    spearman_rank_correlation,
)


def _default_service() -> ScoringService:
    return ScoringService(
        hard_filter=HardFilter(),
        tech_scorer=TechSkillsScorer(),
        exp_scorer=ExpDepthScorer(),
        domain_scorer=DomainScorer(),
        edu_scorer=EducationScorer(),
        lang_scorer=LangCertScorer(),
        penalty_calc=PenaltyCalculator(),
    )


_JD_DEFAULTS: dict[str, Any] = {
    'nice_to_have_skills': [],
    'min_experience_months': None,
    'max_experience_months': None,
    'domains': [],
    'technical_focus': [],
    'preferred_majors': [],
    'education_is_strict': False,
    'languages': [],
    'cert_required': [],
    'cert_preferred': [],
}

_CV_DEFAULTS: dict[str, Any] = {
    'declared_skills': [],
    'work_experiences': [],
    'projects': [],
    'educations': [],
    'languages': [],
    'certificates': [],
    'all_domains': [],
    'all_technical_focus': [],
    'proven_skills': [],
    'total_months_of_experience': 0,
}


def evaluate_ranking_case(
    jd_payload: dict[str, Any],
    cv_entries: list[dict[str, Any]],
    *,
    k: int = 10,
    positive_threshold: float = 2.0,
    service: ScoringService | None = None,
) -> dict[str, Any]:
    """Each cv_entries item: { \"relevance\": float, \"cv\": { ... build_cv_context kwargs } }."""
    svc = service or _default_service()
    jd_kw = {**_JD_DEFAULTS, **jd_payload}
    if isinstance(jd_kw.get('jd_id'), str):
        jd_kw['jd_id'] = UUID(jd_kw['jd_id'])
    jd = build_jd_context(**jd_kw)

    scored: list[dict[str, Any]] = []
    relevances: list[float] = []
    explainability_issues: list[dict[str, Any]] = []

    for entry in cv_entries:
        rel = float(entry['relevance'])
        cv_kw = {**_CV_DEFAULTS, **entry['cv']}
        if isinstance(cv_kw.get('cv_id'), str):
            cv_kw['cv_id'] = UUID(cv_kw['cv_id'])
        cv = build_cv_context(**cv_kw)
        result = svc.score(ScoringInput(jd=jd, cv=cv))
        issues = audit_scoring_explainability(result)
        if issues:
            explainability_issues.append({'cv_id': str(cv.cv_id), 'issues': issues})
        scored.append(
            {
                'cv_id': str(cv.cv_id),
                'relevance': rel,
                'final_score': result.final_score,
                'disqualified': result.disqualified,
            }
        )
        relevances.append(rel)

    return build_ranking_case_report(
        jd_id=str(jd.jd_id),
        scored=scored,
        expert_relevances_list=relevances,
        explainability_issues=explainability_issues,
        k=k,
        positive_threshold=positive_threshold,
    )


def build_ranking_case_report(
    *,
    jd_id: str,
    scored: list[dict[str, Any]],
    expert_relevances_list: list[float],
    explainability_issues: list[dict[str, Any]],
    k: int = 10,
    positive_threshold: float = 2.0,
) -> dict[str, Any]:
    """Compute ranking metrics from pre-scored rows (mutates order via sort on copy)."""
    ranking = sorted(scored, key=lambda row: (-row['final_score'], row['cv_id']))
    system_scores = [row['final_score'] for row in scored]
    expert_relevances = [row['relevance'] for row in scored]
    ranked_rels = [row['relevance'] for row in ranking]
    ks = [k, len(ranking)] if k < len(ranking) else [k]

    ndcg = {
        f'ndcg@{kk}': round(ndcg_at_k(ranked_rels, expert_relevances_list, kk), 4)
        for kk in ks
    }
    return {
        'jd_id': jd_id,
        'cv_count': len(ranking),
        'ranking': ranking,
        'metrics': {
            **ndcg,
            'mrr': round(
                mean_reciprocal_rank(ranked_rels, positive_threshold=positive_threshold),
                4,
            ),
            'spearman': _round_optional(
                spearman_rank_correlation(system_scores, expert_relevances)
            ),
            'kendall_tau': _round_optional(kendall_tau(system_scores, expert_relevances)),
        },
        'explainability_violations': explainability_issues,
    }


def _round_optional(value: float | None) -> float | None:
    return round(value, 4) if value is not None else None


def evaluate_ranking_fixture_data(data: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
    cases = data.get('cases', [data])
    reports = [
        evaluate_ranking_case(case['jd'], case['cvs'], **kwargs) for case in cases
    ]
    return _aggregate_ranking_reports(reports)


def evaluate_ranking_fixture(path: Path, **kwargs: Any) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding='utf-8'))
    return evaluate_ranking_fixture_data(data, **kwargs)


def _aggregate_ranking_reports(reports: list[dict[str, Any]]) -> dict[str, Any]:
    if len(reports) == 1:
        return reports[0]
    mrr_vals = [r['metrics']['mrr'] for r in reports]
    ndcg_keys = [key for key in reports[0]['metrics'] if key.startswith('ndcg@')]
    agg_ndcg = {
        key: round(sum(r['metrics'][key] for r in reports) / len(reports), 4)
        for key in ndcg_keys
    }
    spearman_vals = [r['metrics']['spearman'] for r in reports if r['metrics']['spearman'] is not None]
    kendall_vals = [
        r['metrics']['kendall_tau']
        for r in reports
        if r['metrics']['kendall_tau'] is not None
    ]
    return {
        'case_count': len(reports),
        'aggregate': {
            'mean_mrr': round(sum(mrr_vals) / len(mrr_vals), 4),
            **agg_ndcg,
            'mean_spearman': round(sum(spearman_vals) / len(spearman_vals), 4)
            if spearman_vals
            else None,
            'mean_kendall_tau': round(sum(kendall_vals) / len(kendall_vals), 4)
            if kendall_vals
            else None,
        },
        'cases': reports,
    }