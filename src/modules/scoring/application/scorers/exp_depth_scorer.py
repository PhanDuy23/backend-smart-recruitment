"""ExpDepthScorer — tính S_exp_depth: chiều sâu kinh nghiệm (0–100).

Dựa trên depth_evaluation đã có trong work_experiences/projects
(output của LLM-as-a-Judge từ bước ai/extract).

Công thức tổng hợp:
  S_exp = TOP_WEIGHT * avg(top-N items) + ALL_WEIGHT * avg(all items)

Dùng DEPTH_EVAL_FALLBACK_SCORE khi depth_evaluation = None.
Nhân thêm stack_relevance theo overlap skill item vs JD.
"""

from __future__ import annotations

from modules.scoring.application.skill_requirements import jd_target_canonicals
from modules.scoring.domain.constants import (
    DEPTH_EVAL_FALLBACK_OWNERSHIP,
    DEPTH_EVAL_FALLBACK_SCORE,
    EXP_DEPTH_ALL_WEIGHT,
    EXP_DEPTH_TOP_N,
    EXP_DEPTH_TOP_WEIGHT,
    EXP_STACK_RELEVANCE_FLOOR,
    EXP_STACK_RELEVANCE_NO_ITEM_SKILLS,
    EXP_STACK_RELEVANCE_NO_ITEM_SKILLS_ALIGNED,
    EXP_STACK_RELEVANCE_SPAN,
)
from modules.scoring.domain.interfaces import IExpDepthScorer
from modules.scoring.domain.models import (
    CvScoringContext,
    ExpItemScoreDetail,
    JdScoringContext,
)

_DEV_ROLE_KEYWORDS = (
    'developer', 'engineer', 'backend', 'frontend', 'fullstack',
    'lập trình', 'dev ', ' dev',
)
_QA_SUPPORT_KEYWORDS = (
    'qa', 'quality assurance', 'tester', 'testing engineer',
    'support', 'it support', 'helpdesk', 'manual test',
)
_JUNIOR_LEVELS = frozenset({'INTERN', 'FRESHER', 'JUNIOR'})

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


def _role_relevance(position: str, jd_role: str) -> float:
    pos = (position or '').lower()
    role = (jd_role or '').lower()
    if not role or not any(k in role for k in _DEV_ROLE_KEYWORDS):
        return 1.0
    if any(k in pos for k in _QA_SUPPORT_KEYWORDS):
        return 0.45
    if any(k in pos for k in _DEV_ROLE_KEYWORDS) or 'intern' in pos:
        return 1.0
    return 0.75


def _stack_relevance(
    item: dict,
    jd_skills: set[str],
    role_factor: float,
) -> float:
    if not jd_skills:
        return 1.0
    raw = item.get('skills_canonical') or []
    item_skills = {str(s).strip().lower() for s in raw if s}
    if not item_skills:
        if role_factor >= 0.99:
            return EXP_STACK_RELEVANCE_NO_ITEM_SKILLS_ALIGNED
        return EXP_STACK_RELEVANCE_NO_ITEM_SKILLS
    matched = len(item_skills & jd_skills)
    if matched == 0:
        return EXP_STACK_RELEVANCE_FLOOR
    # Không phạt skill ngoài JD trên item đúng stack. 3 skill JD khớp ≈ đủ.
    recall = matched / len(jd_skills)
    strength = max(recall, min(1.0, matched / 3.0))
    return EXP_STACK_RELEVANCE_FLOOR + EXP_STACK_RELEVANCE_SPAN * strength


def _parse_item(
    item: dict,
    item_type: str,
    *,
    jd_role: str = '',
    jd_level: str | None = None,
    jd_skills: set[str] | None = None,
) -> ExpItemScoreDetail:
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
    position = item.get('position', '') if item_type == 'work_experience' else item.get('role', '')
    role_factor = _role_relevance(position, jd_role) if item_type == 'work_experience' else 1.0
    stack_factor = _stack_relevance(item, jd_skills or set(), role_factor)
    normalized_score = (
        base_score
        * _ownership_factor(ownership)
        * type_weight
        * role_factor
        * stack_factor
    )

    if (
        jd_level
        and jd_level.upper() in _JUNIOR_LEVELS
        and complexity >= 3.0
        and not used_fallback
    ):
        normalized_score = min(100.0, normalized_score * 1.08)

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

        jd_skills = {
            c.lower()
            for c in jd_target_canonicals(
                jd.must_have_skills, jd.skill_or_groups, jd.nice_to_have_skills,
            )
            if c
        }

        all_details: list[ExpItemScoreDetail] = []

        for we in cv.work_experiences:
            all_details.append(_parse_item(
                we,
                'work_experience',
                jd_role=jd.role,
                jd_level=jd.level,
                jd_skills=jd_skills,
            ))

        for proj in cv.projects:
            all_details.append(_parse_item(
                proj,
                'project',
                jd_role=jd.role,
                jd_level=jd.level,
                jd_skills=jd_skills,
            ))

        if not all_details:
            return 0.0, []

        # Sort DESC theo normalized_score để lấy top-N
        sorted_details = sorted(all_details, key=lambda d: d.normalized_score, reverse=True)

        top_n = sorted_details[:EXP_DEPTH_TOP_N]
        avg_top = sum(d.normalized_score for d in top_n) / len(top_n)
        avg_all = sum(d.normalized_score for d in all_details) / len(all_details)

        s_exp = EXP_DEPTH_TOP_WEIGHT * avg_top + EXP_DEPTH_ALL_WEIGHT * avg_all

        return round(max(0.0, min(100.0, s_exp)), 2), all_details
