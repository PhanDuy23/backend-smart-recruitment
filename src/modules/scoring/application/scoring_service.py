"""ScoringService — orchestrator của toàn bộ pipeline chấm điểm.

Thứ tự thực hiện:
  1. HardFilter.check()   -> disqualified sớm nếu không đạt knockout rule
  2. Sub-scorers          -> ComponentScores (Python thuần, không gọi LLM/embedding)
  3. PenaltyCalculator    -> PenaltyDetail
  4. Aggregate            -> weighted_sum - penalty -> clamp(0, 100) -> FinalScore
  5. Build reasons        -> ScoringReasons (1 câu per tiêu chí, lưu DB)
"""

from __future__ import annotations

from modules.scoring.domain.constants import (
    PENALTY_LOW_TECH_MIN_FACTOR,
    PENALTY_LOW_TECH_SKILL_THRESHOLD,
    PENALTY_MAX_TOTAL,
)
from modules.scoring.domain.interfaces import (
    IDomainScorer,
    IEducationScorer,
    IExpDepthScorer,
    IHardFilter,
    ILangCertScorer,
    IPenaltyCalculator,
    IScoringService,
    ITechSkillsScorer,
)
from modules.scoring.domain.models import (
    ComponentScores,
    CvScoringContext,
    ExpItemScoreDetail,
    JdScoringContext,
    PenaltyDetail,
    ScoringInput,
    ScoringReasons,
    ScoringResult,
    ScoringWeights,
    SkillScoreDetail,
)

_SKILL_DISPLAY_NAMES: dict[str, str] = {
    'git': 'Git',
    'rest_api': 'REST API',
    'fastapi': 'FastAPI',
    'react': 'React',
    'postgresql': 'PostgreSQL',
    'redis': 'Redis',
    'typescript': 'TypeScript',
    'nodejs': 'Node.js',
    'csharp': 'C#',
    'dotnet': '.NET',
    'docker': 'Docker',
    'kubernetes': 'Kubernetes',
    'aws': 'AWS',
}


def _skill_display_name(canonical: str) -> str:
    key = (canonical or '').strip().lower()
    if not key:
        return canonical
    if key in _SKILL_DISPLAY_NAMES:
        return _SKILL_DISPLAY_NAMES[key]
    return key.replace('_', ' ').title()


def _skill_list_vi(canonicals: list[str]) -> str:
    return ', '.join(_skill_display_name(c) for c in canonicals)


def _build_tech_reason(
    tech_detail: list[SkillScoreDetail],
    nice_matched: list[str],
    nice_missing: list[str],
) -> str:
    if not tech_detail:
        return 'JD không yêu cầu kỹ năng kỹ thuật cụ thể.'

    proven = [d.canonical for d in tech_detail if d.evidence == 'proven']
    declared = [d.canonical for d in tech_detail if d.evidence == 'declared_only']
    missing = [d.canonical for d in tech_detail if d.evidence == 'missing']
    total = len(tech_detail)

    parts: list[str] = [
        (
            f'Kỹ năng bắt buộc: {len(proven)}/{total} đã chứng minh '
            f'(xuất hiện trong kinh nghiệm làm việc hoặc dự án)'
        ),
    ]
    if declared:
        parts.append(
            f'Chỉ khai báo trong danh sách kỹ năng, chưa có bằng chứng thực chiến '
            f'({len(declared)}): {_skill_list_vi(declared)}'
        )
    if missing:
        parts.append(
            f'Thiếu hoàn toàn — không khai báo và không chứng minh '
            f'({len(missing)}): {_skill_list_vi(missing)}'
        )

    nice_total = len(nice_matched) + len(nice_missing)
    if nice_total > 0:
        parts.append(
            f'Kỹ năng ưu tiên (nice-to-have): {len(nice_matched)}/{nice_total} '
            f'đã chứng minh qua công việc/dự án'
        )
        if nice_matched:
            parts.append(
                f'Đã đạt ({len(nice_matched)}): {_skill_list_vi(nice_matched)}'
            )
        if nice_missing:
            parts.append(
                f'Chưa chứng minh ({len(nice_missing)}): {_skill_list_vi(nice_missing)}'
            )

    return '. '.join(parts) + '.'


def _build_exp_reason(exp_detail: list[ExpItemScoreDetail]) -> str:
    if not exp_detail:
        return 'CV không có kinh nghiệm/dự án.'

    sorted_items = sorted(exp_detail, key=lambda d: d.normalized_score, reverse=True)
    top_n = sorted_items[:3]
    avg_top = sum(d.normalized_score for d in top_n) / len(top_n)
    avg_all = sum(d.normalized_score for d in exp_detail) / len(exp_detail)
    fallback_count = sum(1 for d in exp_detail if d.used_fallback)

    reason = f'avg top-{len(top_n)}: {avg_top:.1f}, avg all: {avg_all:.1f}'
    if fallback_count:
        reason += f'. {fallback_count} mục chưa được đánh giá chiều sâu.'
    else:
        reason += '. Tất cả đã được đánh giá.'
    return reason


def _build_domain_reason(domain_detail: dict) -> str:
    matched_d = domain_detail.get('domain_matched', [])
    missing_d = domain_detail.get('domain_missing', [])
    matched_f = domain_detail.get('focus_matched', [])
    missing_f = domain_detail.get('focus_missing', [])

    total_d = len(matched_d) + len(missing_d)
    total_f = len(matched_f) + len(missing_f)

    if total_d == 0 and total_f == 0:
        return 'JD không yêu cầu domain hay technical focus cụ thể.'

    parts = []
    if total_d > 0:
        d_str = f'{len(matched_d)}/{total_d} domains khớp'
        if missing_d:
            d_str += f' (thiếu: {", ".join(missing_d)})'
        parts.append(d_str)
    if total_f > 0:
        f_str = f'{len(matched_f)}/{total_f} technical focus khớp'
        if missing_f:
            f_str += f' (thiếu: {", ".join(missing_f)})'
        parts.append(f_str)

    return '. '.join(parts) + '.'


def _build_edu_reason(edu_detail: dict) -> str:
    summary = edu_detail.get('edu_summary', '')
    return summary if summary else 'Không có thông tin học vấn.'


def _build_lang_cert_reason(lang_detail: dict) -> str:
    summary = lang_detail.get('lang_cert_summary', '')
    return summary if summary else 'JD không yêu cầu ngoại ngữ hay chứng chỉ.'


def _build_penalty_reason(penalty: PenaltyDetail) -> str:
    if penalty.total == 0:
        return 'Không có điểm phạt.'

    parts = []
    if penalty.missing_must_have_penalty > 0:
        skills = ', '.join(penalty.missing_must_have_skills)
        parts.append(f'Thiếu {skills} (-{penalty.missing_must_have_penalty:.1f})')
    if penalty.exp_range_penalty > 0:
        parts.append(
            f'Thiếu {penalty.exp_range_shortage_months} tháng kinh nghiệm'
            f' (-{penalty.exp_range_penalty:.1f})'
        )
    if penalty.hard_constraint_penalty > 0:
        violations = ', '.join(penalty.hard_constraint_violations)
        parts.append(f'Vi phạm điều kiện bắt buộc ({violations})'
                     f' (-{penalty.hard_constraint_penalty:.1f})')
    if penalty.job_hopping_penalty > 0:
        parts.append(f'Job hopping (-{penalty.job_hopping_penalty:.1f})')
    if penalty.employment_gap_penalty > 0:
        parts.append(f'Khoảng trống việc làm (-{penalty.employment_gap_penalty:.1f})')
    if penalty.keyword_stuffing_penalty > 0:
        parts.append(f'Nhồi từ khóa (-{penalty.keyword_stuffing_penalty:.1f})')

    return '. '.join(parts) + '.'


def _effective_weights(jd: JdScoringContext) -> ScoringWeights:
    """Chuyển trọng số tiêu chí không áp dụng sang tech + experience."""
    w = jd.weights
    weak_degree = jd.required_degree in ('none', 'college') and not jd.education_is_strict
    edu_inactive = weak_degree
    has_lang_req = any(
        lr.get('requirement_type') not in (None, 'none') for lr in jd.languages
    )
    has_cert_req = bool(jd.cert_required or jd.cert_preferred)
    lang_inactive = not has_lang_req and not has_cert_req

    freed = 0.0
    tech = w.tech_skills
    exp = w.experience_depth
    dom = w.domain_semantic
    edu = w.education
    lang = w.language_cert

    if edu_inactive:
        freed += edu
        edu = 0.0
    if lang_inactive:
        freed += lang
        lang = 0.0
    if freed > 0:
        tech += freed * 0.55
        exp += freed * 0.45

    total = tech + exp + dom + edu + lang
    if total <= 0:
        return ScoringWeights()
    scale = 1.0 / total
    return ScoringWeights(
        tech_skills=tech * scale,
        experience_depth=exp * scale,
        domain_semantic=dom * scale,
        education=edu * scale,
        language_cert=lang * scale,
    )


def _build_reasons(
    tech_detail: list[SkillScoreDetail],
    nice_matched: list[str],
    nice_missing: list[str],
    exp_detail: list[ExpItemScoreDetail],
    domain_detail: dict,
    edu_detail: dict,
    lang_detail: dict,
    penalty: PenaltyDetail,
) -> ScoringReasons:
    return ScoringReasons(
        tech=_build_tech_reason(tech_detail, nice_matched, nice_missing),
        exp=_build_exp_reason(exp_detail),
        domain=_build_domain_reason(domain_detail),
        edu=_build_edu_reason(edu_detail),
        lang_cert=_build_lang_cert_reason(lang_detail),
        penalty=_build_penalty_reason(penalty),
    )


class ScoringService(IScoringService):

    def __init__(
        self,
        hard_filter: IHardFilter,
        tech_scorer: ITechSkillsScorer,
        exp_scorer: IExpDepthScorer,
        domain_scorer: IDomainScorer,
        edu_scorer: IEducationScorer,
        lang_scorer: ILangCertScorer,
        penalty_calc: IPenaltyCalculator,
    ) -> None:
        self._hard_filter = hard_filter
        self._tech_scorer = tech_scorer
        self._exp_scorer = exp_scorer
        self._domain_scorer = domain_scorer
        self._edu_scorer = edu_scorer
        self._lang_scorer = lang_scorer
        self._penalty_calc = penalty_calc

    def score(self, input_data: ScoringInput) -> ScoringResult:
        cv: CvScoringContext = input_data.cv
        jd: JdScoringContext = input_data.jd

        # Hard filter
        disqualified, dis_reasons = self._hard_filter.check(cv, jd)
        if disqualified:
            return ScoringResult(
                cv_id=cv.cv_id,
                jd_id=jd.jd_id,
                final_score=0.0,
                weighted_sum=0.0,
                component_scores=ComponentScores(),
                weights_used=jd.weights,
                penalty=PenaltyDetail(),
                reasons=ScoringReasons(
                    penalty='; '.join(dis_reasons)
                ),
                disqualified=True,
                disqualification_reasons=dis_reasons,
            )

        # Sub-scorers
        s_tech,   tech_detail   = self._tech_scorer.score(cv, jd)
        s_exp,    exp_detail    = self._exp_scorer.score(cv, jd)
        s_domain, domain_detail = self._domain_scorer.score(cv, jd)
        s_edu,    edu_detail    = self._edu_scorer.score(cv, jd)
        s_lang,   lang_detail   = self._lang_scorer.score(cv, jd)

        # Penalty
        penalty = self._penalty_calc.calculate(cv, jd)
        if s_tech < PENALTY_LOW_TECH_SKILL_THRESHOLD:
            factor = max(PENALTY_LOW_TECH_MIN_FACTOR, s_tech / PENALTY_LOW_TECH_SKILL_THRESHOLD)
            penalty.keyword_stuffing_penalty = round(
                penalty.keyword_stuffing_penalty * factor, 2,
            )
        capped_penalty = min(penalty.total, PENALTY_MAX_TOTAL)

        # Aggregate
        w: ScoringWeights = _effective_weights(jd)
        weighted_sum = (
            w.tech_skills      * s_tech
            + w.experience_depth * s_exp
            + w.domain_semantic  * s_domain
            + w.education        * s_edu
            + w.language_cert    * s_lang
        )
        final_score = max(0.0, min(100.0, weighted_sum - capped_penalty))

        # Nice-to-have lists for reasons
        nice_to_have_canonicals = {
            s.get('canonical', '') for s in jd.nice_to_have_skills
        }
        tech_nice_matched = [
            c for c in nice_to_have_canonicals if c in cv.proven_skills
        ]
        tech_nice_missing = [
            c for c in nice_to_have_canonicals if c not in cv.proven_skills
        ]

        reasons = _build_reasons(
            tech_detail=tech_detail,
            nice_matched=tech_nice_matched,
            nice_missing=tech_nice_missing,
            exp_detail=exp_detail,
            domain_detail=domain_detail,
            edu_detail=edu_detail,
            lang_detail=lang_detail,
            penalty=penalty,
        )

        unevaluated = [d for d in exp_detail if d.used_fallback]

        return ScoringResult(
            cv_id=cv.cv_id,
            jd_id=jd.jd_id,
            final_score=round(final_score, 2),
            weighted_sum=round(weighted_sum, 2),
            component_scores=ComponentScores(
                tech_skills=round(s_tech, 2),
                experience_depth=round(s_exp, 2),
                domain_semantic=round(s_domain, 2),
                education=round(s_edu, 2),
                language_cert=round(s_lang, 2),
            ),
            weights_used=w,
            penalty=penalty,
            reasons=reasons,
            has_unevaluated_items=bool(unevaluated),
            unevaluated_item_titles=[d.title for d in unevaluated],
        )
