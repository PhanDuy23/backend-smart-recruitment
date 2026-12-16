"""Session / case dashboards for ranking evaluation APIs."""

from __future__ import annotations

from typing import Any

RELEVANCE_SCALE: dict[int, str] = {
    0: 'Không đạt / lệch JD',
    1: 'Phù hợp yếu',
    2: 'Phù hợp khá',
    3: 'Rất phù hợp',
}

DEFAULT_POSITIVE_THRESHOLD = 2.0
DEFAULT_NDCG_K = 10


def _ideal_rank_by_relevance(ranking: list[dict[str, Any]]) -> dict[str, int]:
    ideal_order = sorted(ranking, key=lambda row: (-row['relevance'], row['cv_id']))
    return {row['cv_id']: idx + 1 for idx, row in enumerate(ideal_order)}


def build_ranking_eval_dashboard(
    report: dict[str, Any],
    *,
    k: int = DEFAULT_NDCG_K,
    positive_threshold: float = DEFAULT_POSITIVE_THRESHOLD,
) -> dict[str, Any]:
    """Charts / tables for a single JD case report (output of evaluate_ranking_case)."""
    ranking = report.get('ranking') or []
    metrics = report.get('metrics') or {}
    ideal_rank = _ideal_rank_by_relevance(ranking)
    explainability = report.get('explainability_violations') or []

    comparison: list[dict[str, Any]] = []
    for system_rank, row in enumerate(ranking, start=1):
        cid = row['cv_id']
        ideal = ideal_rank[cid]
        comparison.append(
            {
                'cv_id': cid,
                'relevance': row['relevance'],
                'relevance_label': RELEVANCE_SCALE.get(int(row['relevance']), str(row['relevance'])),
                'final_score': row['final_score'],
                'disqualified': row.get('disqualified', False),
                'system_rank': system_rank,
                'ideal_rank': ideal,
                'rank_delta': system_rank - ideal,
            }
        )

    positive_count = sum(1 for row in ranking if row['relevance'] >= positive_threshold)
    violation_cv_ids = {item['cv_id'] for item in explainability if isinstance(item, dict)}

    return {
        'relevance_scale': RELEVANCE_SCALE,
        'config': {
            'ndcg_k': k,
            'positive_threshold': positive_threshold,
        },
        'overview': {
            'cv_count': report.get('cv_count', len(ranking)),
            'labeled_positive_count': positive_count,
            'explainability_violation_count': len(explainability),
            'explainability_violation_cv_count': len(violation_cv_ids),
            **metrics,
        },
        'metrics_chart': {
            'items': [
                {'metric': key, 'value': metrics.get(key)}
                for key in sorted(metrics.keys())
            ],
        },
        'ranking_comparison': comparison,
        'per_cv_detail': ranking,
        'explainability_violations': explainability,
    }


def build_multi_case_ranking_dashboard(
    fixture_report: dict[str, Any],
    *,
    k: int = DEFAULT_NDCG_K,
    positive_threshold: float = DEFAULT_POSITIVE_THRESHOLD,
) -> dict[str, Any]:
    """Wrap single-case or multi-case fixture evaluation for API response."""
    if 'cases' not in fixture_report:
        return {
            'case_count': 1,
            'overall': fixture_report.get('metrics'),
            'dashboard': build_ranking_eval_dashboard(
                fixture_report, k=k, positive_threshold=positive_threshold
            ),
            'cases': None,
            **fixture_report,
        }

    case_dashboards = [
        build_ranking_eval_dashboard(case, k=k, positive_threshold=positive_threshold)
        for case in fixture_report['cases']
    ]
    return {
        'case_count': fixture_report['case_count'],
        'overall': fixture_report.get('aggregate'),
        'dashboard': {
            'relevance_scale': RELEVANCE_SCALE,
            'config': {'ndcg_k': k, 'positive_threshold': positive_threshold},
            'per_case_summary': [
                {
                    'jd_id': case.get('jd_id'),
                    'cv_count': dash['overview']['cv_count'],
                    **{k: v for k, v in dash['overview'].items() if k.startswith('ndcg') or k in ('mrr', 'spearman', 'kendall_tau')},
                }
                for case, dash in zip(fixture_report['cases'], case_dashboards, strict=True)
            ],
        },
        'cases': [
            {**case, 'dashboard': dash}
            for case, dash in zip(fixture_report['cases'], case_dashboards, strict=True)
        ],
    }