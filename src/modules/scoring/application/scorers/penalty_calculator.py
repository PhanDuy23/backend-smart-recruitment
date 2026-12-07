"""PenaltyCalculator — tính P_penalty: điểm trừ trực tiếp (không nhân trọng số).

Các nguồn penalty:
  1. Thiếu must-have skills (không có cả proven lẫn declared_only)
  2. Thiếu min_experience_months (vượt threshold mới bắt đầu tính)
  3. Vi phạm hard constraint (is_strict education, required language)
  4. Red flags (job hopping, employment gap, keyword stuffing)

Tổng penalty được cap tại PENALTY_MAX_TOTAL ở scoring_service khi áp vào FinalScore.
"""

from __future__ import annotations

from modules.scoring.domain.constants import (
    EXP_RANGE_PENALTY_THRESHOLD_MONTHS,
    KEYWORD_STUFFING_HEAVY_THRESHOLD,
    KEYWORD_STUFFING_THRESHOLD,
    PENALTY_EMPLOYMENT_GAP,
    PENALTY_HARD_CONSTRAINT_VIOLATION,
    PENALTY_JOB_HOPPING,
    PENALTY_KEYWORD_STUFFING_HEAVY,
    PENALTY_KEYWORD_STUFFING_MILD,
    PENALTY_MAX_EXP_RANGE,
    PENALTY_MAX_MISSING_SKILLS,
    PENALTY_PER_MISSING_MUST_HAVE,
    PENALTY_PER_MONTH_BELOW_MIN_EXP,
)
from modules.scoring.domain.interfaces import IPenaltyCalculator
from modules.scoring.domain.models import (
    CvScoringContext,
    JdScoringContext,
    PenaltyDetail,
)

_DEGREE_ORDER = ['none', 'college', 'bachelor', 'master', 'phd']
_LANG_LEVEL_ORDER = [
    'beginner', 'elementary', 'intermediate', 'advanced', 'fluent', 'native',
]
_EMPLOYMENT_GAP_THRESHOLD_MONTHS = 6


def _degree_rank(degree: str | None) -> int:
    try:
        return _DEGREE_ORDER.index((degree or 'none').lower())
    except ValueError:
        return 0


def _lang_rank(level: str | None) -> int:
    try:
        return _LANG_LEVEL_ORDER.index((level or '').lower())
    except ValueError:
        return -1


def _best_cv_degree_rank(educations: list[dict]) -> int:
    best = 0
    for edu in educations:
        r = _degree_rank(edu.get('degree'))
        if r > best:
            best = r
    return best


class PenaltyCalculator(IPenaltyCalculator):

    def calculate(
        self,
        cv: CvScoringContext,
        jd: JdScoringContext,
    ) -> PenaltyDetail:

        detail = PenaltyDetail()

        # 1. Missing must-have skills
        missing_skills: list[str] = []
        for skill in jd.must_have_skills:
            canonical = skill.get('canonical') or ''
            if (
                canonical
                and canonical not in cv.proven_skills
                and canonical not in cv.declared_only_skills
            ):
                missing_skills.append(canonical)

        detail.missing_must_have_skills = missing_skills
        detail.missing_must_have_penalty = min(
            len(missing_skills) * PENALTY_PER_MISSING_MUST_HAVE,
            PENALTY_MAX_MISSING_SKILLS,
        )

        # 2. Experience range shortage
        min_exp = jd.min_experience_months or 0
        if min_exp > 0:
            shortage = max(
                0,
                min_exp
                - cv.total_months_of_experience
                - EXP_RANGE_PENALTY_THRESHOLD_MONTHS,
            )
            detail.exp_range_shortage_months = shortage
            detail.exp_range_penalty = min(
                shortage * PENALTY_PER_MONTH_BELOW_MIN_EXP,
                PENALTY_MAX_EXP_RANGE,
            )

        # 3. Hard constraint violations
        violations: list[str] = []

        if jd.education_is_strict and jd.required_degree != 'none':
            jd_rank = _degree_rank(jd.required_degree)
            cv_rank = _best_cv_degree_rank(cv.educations)
            if cv_rank < jd_rank:
                violations.append(f'education: cần {jd.required_degree}')

        for lang_req in jd.languages:
            if lang_req.get('requirement_type') != 'required':
                continue
            lang_name = (lang_req.get('language') or '').lower()
            jd_lv_rank = _lang_rank(lang_req.get('min_level'))

            cv_lv_rank = -1
            for cv_lang in cv.languages:
                name = (
                    cv_lang.get('language_name') or cv_lang.get('language') or ''
                ).lower()
                if lang_name in name or name in lang_name:
                    r = _lang_rank(cv_lang.get('proficiency'))
                    if r > cv_lv_rank:
                        cv_lv_rank = r

            if cv_lv_rank < jd_lv_rank:
                violations.append(
                    f'language: {lang_name} (cần {lang_req.get("min_level")})'
                )

        detail.hard_constraint_violations = violations
        detail.hard_constraint_penalty = min(
            len(violations) * PENALTY_HARD_CONSTRAINT_VIOLATION,
            30.0,
        )

        # 4. Red flags
        if cv.job_hopping_detected:
            detail.job_hopping_penalty = PENALTY_JOB_HOPPING

        if cv.employment_gaps_months > _EMPLOYMENT_GAP_THRESHOLD_MONTHS:
            detail.employment_gap_penalty = PENALTY_EMPLOYMENT_GAP

        ratio = cv.keyword_stuffing_ratio
        if ratio > KEYWORD_STUFFING_HEAVY_THRESHOLD:
            detail.keyword_stuffing_penalty = PENALTY_KEYWORD_STUFFING_HEAVY
        elif ratio > KEYWORD_STUFFING_THRESHOLD:
            detail.keyword_stuffing_penalty = PENALTY_KEYWORD_STUFFING_MILD

        return detail
