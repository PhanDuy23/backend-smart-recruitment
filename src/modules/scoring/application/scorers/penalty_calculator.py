"""PenaltyCalculator — tính P_penalty: điểm trừ trực tiếp (không nhân trọng số)."""

from __future__ import annotations

from modules.scoring.application.skill_requirements import (
    jd_target_canonicals,
    missing_requirement_labels,
    resolve_skill_requirements,
    weighted_missing_units,
)
from modules.scoring.domain.constants import (
    EXP_RANGE_PENALTY_THRESHOLD_MONTHS,
    JOB_HOPPING_MIN_FORMAL_MONTHS,
    KEYWORD_STUFFING_HEAVY_THRESHOLD,
    KEYWORD_STUFFING_THRESHOLD,
    PENALTY_EMPLOYMENT_GAP,
    PENALTY_HARD_CONSTRAINT_VIOLATION,
    PENALTY_JOB_HOPPING,
    PENALTY_KEYWORD_STUFFING_HEAVY,
    PENALTY_KEYWORD_STUFFING_MILD,
    PENALTY_MAX_EXP_RANGE,
    PENALTY_MAX_MISSING_SKILLS,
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
_INTERNSHIP_TYPES = frozenset({'INTERNSHIP', 'PART_TIME'})
_INTERN_POSITION_HINTS = ('intern', 'thực tập', 'thuc tap')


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


def _is_internship_work(item: dict) -> bool:
    emp = str(item.get('employment_type') or '').upper()
    if emp in _INTERNSHIP_TYPES:
        return True
    position = str(item.get('position') or '').lower()
    return any(hint in position for hint in _INTERN_POSITION_HINTS)


def _job_hopping_applies(cv: CvScoringContext) -> bool:
    if not cv.job_hopping_detected:
        return False
    if cv.total_months_of_experience < JOB_HOPPING_MIN_FORMAL_MONTHS:
        return False
    short_formal = 0
    for item in cv.work_experiences:
        if _is_internship_work(item):
            continue
        months = item.get('duration_months')
        if months is not None and 0 < months < 12:
            short_formal += 1
    if cv.work_experiences and short_formal < 2:
        return False
    return True


def _jd_keyword_stuffing_ratio(cv: CvScoringContext, jd: JdScoringContext) -> float:
    jd_skills = {
        c.lower()
        for c in jd_target_canonicals(
            jd.must_have_skills, jd.skill_or_groups, jd.nice_to_have_skills,
        )
        if c
    }
    if not jd_skills:
        return 0.0
    proven = {c.lower() for c in cv.proven_skills}
    declared = {c.lower() for c in cv.declared_only_skills}
    claimed = (proven | declared) & jd_skills
    if not claimed:
        return 0.0
    declared_jd = declared & jd_skills
    return len(declared_jd) / len(claimed)


class PenaltyCalculator(IPenaltyCalculator):

    def calculate(
        self,
        cv: CvScoringContext,
        jd: JdScoringContext,
    ) -> PenaltyDetail:

        detail = PenaltyDetail()

        resolved = resolve_skill_requirements(jd.must_have_skills, jd.skill_or_groups)
        missing_skills = missing_requirement_labels(
            resolved, cv.proven_skills, cv.declared_only_skills,
        )
        missing_weight = weighted_missing_units(
            resolved, cv.proven_skills, cv.declared_only_skills, jd.role,
        )
        missing_ratio = missing_weight / resolved.total_units

        detail.missing_must_have_skills = missing_skills
        detail.missing_must_have_penalty = round(
            missing_ratio * PENALTY_MAX_MISSING_SKILLS, 2,
        )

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

        if _job_hopping_applies(cv):
            detail.job_hopping_penalty = PENALTY_JOB_HOPPING

        if cv.employment_gaps_months > _EMPLOYMENT_GAP_THRESHOLD_MONTHS:
            detail.employment_gap_penalty = PENALTY_EMPLOYMENT_GAP

        if cv.depth_evaluation_complete:
            ratio = _jd_keyword_stuffing_ratio(cv, jd)
            if ratio > KEYWORD_STUFFING_HEAVY_THRESHOLD:
                detail.keyword_stuffing_penalty = PENALTY_KEYWORD_STUFFING_HEAVY
            elif ratio > KEYWORD_STUFFING_THRESHOLD:
                detail.keyword_stuffing_penalty = PENALTY_KEYWORD_STUFFING_MILD

        return detail
