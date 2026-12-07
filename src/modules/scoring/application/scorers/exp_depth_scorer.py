"""ExpDepthScorer — tính S_exp_depth: chiều sâu kinh nghiệm (0–100).

Dựa trên depth_evaluation đã có trong work_experiences/projects
(output của LLM-as-a-Judge từ bước ai/extract).

Công thức tổng hợp:
  S_exp = TOP_WEIGHT * avg(top-N items) + ALL_WEIGHT * avg(all items)

Dùng DEPTH_EVAL_FALLBACK_SCORE khi depth_evaluation = None.
"""

from __future__ import annotations

from modules.scoring.domain.constants import (
    DEPTH_EVAL_FALLBACK_OWNERSHIP,
    DEPTH_EVAL_FALLBACK_SCORE,
    EXP_DEPTH_ALL_WEIGHT,
    EXP_DEPTH_TOP_N,
    EXP_DEPTH_TOP_WEIGHT,
)
from modules.scoring.domain.interfaces import IExpDepthScorer
from modules.scoring.domain.models import (
    CvScoringContext,
    ExpItemScoreDetail,
    JdScoringContext,
)

_OWNERSHIP_FACTOR: dict[str, float] = {
    'Executor':         0.60,
    'Contributor':      0.75,
    'Core Contributor': 0.85,
    'Feature Owner':    0.95,
    'Lead':             1.00,
}

# work_experience có trọng số cao hơn project vì là kinh nghiệm thực tế
_ITEM_TYPE_WEIGHT: dict[str, float] = {
    'work_experience': 1.2,
    'project':         1.0,
}


def _ownership_factor(level: str) -> float:
    return _OWNERSHIP_FACTOR.get(level, 0.60)


def _parse_item(item: dict, item_type: str) -> ExpItemScoreDetail:
    """Parse một work_experience hoặc project thành ExpItemScoreDetail."""
    depth_eval = item.get('depth_evaluation')
    used_fallback = depth_eval is None

    if used_fallback:
        complexity = DEPTH_EVAL_FALLBACK_SCORE
        impact = DEPTH_EVAL_FALLBACK_SCORE
        ownership = DEPTH_EVAL_FALLBACK_OWNERSHIP
    else:
        complexity = float(depth_eval.get('technical_complexity_score', DEPTH_EVAL_FALLBACK_SCORE))
        impact = float(depth_eval.get('impact_score', DEPTH_EVAL_FALLBACK_SCORE))
        ownership = depth_eval.get('ownership_level', DEPTH_EVAL_FALLBACK_OWNERSHIP)

    # Giữ trong [1, 5]
    complexity = max(1.0, min(5.0, complexity))
    impact = max(1.0, min(5.0, impact))

    raw_score = (complexity + impact) / 2.0          # thang 1–5
    base_score = (raw_score / 5.0) * 100.0            # thang 0–100
    type_weight = _ITEM_TYPE_WEIGHT.get(item_type, 1.0)
    normalized_score = base_score * _ownership_factor(ownership) * type_weight

    # Lấy title theo item_type
    if item_type == 'work_experience':
        title = f"{item.get('position', 'N/A')} @ {item.get('company_name', 'N/A')}"
    else:
        title = item.get('name', 'N/A')

    return ExpItemScoreDetail(
        item_type=item_type,
        title=title,
        complexity_score=complexity,
        impact_score=impact,
        ownership_level=ownership,
        normalized_score=round(normalized_score, 2),
        used_fallback=used_fallback,
    )


class ExpDepthScorer(IExpDepthScorer):

    def score(
        self,
        cv: CvScoringContext,
        jd: JdScoringContext,
    ) -> tuple[float, list[ExpItemScoreDetail]]:

        all_details: list[ExpItemScoreDetail] = []

        for we in cv.work_experiences:
            all_details.append(_parse_item(we, 'work_experience'))

        for proj in cv.projects:
            all_details.append(_parse_item(proj, 'project'))

        if not all_details:
            return 0.0, []

        # Sort DESC theo normalized_score để lấy top-N
        sorted_details = sorted(all_details, key=lambda d: d.normalized_score, reverse=True)

        top_n = sorted_details[:EXP_DEPTH_TOP_N]
        avg_top = sum(d.normalized_score for d in top_n) / len(top_n)
        avg_all = sum(d.normalized_score for d in all_details) / len(all_details)

        s_exp = EXP_DEPTH_TOP_WEIGHT * avg_top + EXP_DEPTH_ALL_WEIGHT * avg_all

        return round(max(0.0, min(100.0, s_exp)), 2), all_details
