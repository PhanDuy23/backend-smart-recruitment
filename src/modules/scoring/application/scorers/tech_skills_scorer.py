"""TechSkillsScorer — tính S_tech: độ khớp kỹ năng kỹ thuật (0–100).

Phân biệt 3 mức bằng chứng:
  proven        → kỹ năng xuất hiện trong work_experiences / projects
  declared_only → chỉ liệt kê trong skills[], không có bằng chứng thực tế
  missing       → không có ở cả hai

Yêu cầu AND (core must-have) + OR (skill_or_groups) được chuẩn hóa qua skill_requirements.
"""

from __future__ import annotations

from modules.scoring.application.skill_requirements import (
    cv_has_canonical,
    or_group_satisfied,
    resolve_skill_requirements,
)
from modules.scoring.domain.constants import (
    DECLARED_ONLY_SCORE_FACTOR,
    DEFAULT_MONTHS_USED_CAP,
    DEFAULT_SCORE_NO_SKILLS,
    MONTHS_USED_CAP_BY_LEVEL,
    MUST_HAVE_WEIGHT_IN_TECH,
    NICE_TO_HAVE_WEIGHT_IN_TECH,
)
from modules.scoring.domain.interfaces import ITechSkillsScorer
from modules.scoring.domain.models import (
    CvScoringContext,
    JdScoringContext,
    SkillScoreDetail,
)

# Hệ số điểm theo min_proficiency — ứng viên cần đạt mức này để được điểm đủ
_PROFICIENCY_FACTOR: dict[str | None, float] = {
    None:      0.70,
    'basic':   0.60,
    'working': 0.80,
    'strong':  1.00,
}


def _months_cap(level: str | None) -> int:
    if level:
        return MONTHS_USED_CAP_BY_LEVEL.get(level.upper(), DEFAULT_MONTHS_USED_CAP)
    return DEFAULT_MONTHS_USED_CAP


def _score_canonical(
    cv: CvScoringContext,
    canonical: str,
    min_prof: str | None,
    cap: int,
) -> tuple[float, str, int, int, bool]:
    months_used = cv.proven_skills.get(canonical, 0)
    months_capped = min(months_used, cap)
    prof_factor = _PROFICIENCY_FACTOR.get(min_prof, 0.70)

    if canonical in cv.proven_skills:
        evidence = 'proven'
        raw = prof_factor * (months_capped / cap) if cap > 0 else prof_factor
        skill_score = max(raw, prof_factor * 0.5)
        proficiency_met = True
    elif canonical in cv.declared_only_skills:
        evidence = 'declared_only'
        months_used = 0
        months_capped = 0
        skill_score = DECLARED_ONLY_SCORE_FACTOR
        proficiency_met = False
    else:
        evidence = 'missing'
        months_used = 0
        months_capped = 0
        skill_score = 0.0
        proficiency_met = False

    return skill_score, evidence, months_used, months_capped, proficiency_met


class TechSkillsScorer(ITechSkillsScorer):

    def score(
        self,
        cv: CvScoringContext,
        jd: JdScoringContext,
    ) -> tuple[float, list[SkillScoreDetail]]:

        must_have = jd.must_have_skills
        nice_to_have = jd.nice_to_have_skills

        if not must_have and not nice_to_have and not jd.skill_or_groups:
            return DEFAULT_SCORE_NO_SKILLS, []

        resolved = resolve_skill_requirements(must_have, jd.skill_or_groups)
        cap = _months_cap(jd.level)
        details: list[SkillScoreDetail] = []
        requirement_sum = 0.0
        unit_count = resolved.total_units

        for skill in resolved.core_must_have:
            canonical = skill.get('canonical') or ''
            min_prof = skill.get('min_proficiency')
            skill_score, evidence, months_used, months_capped, proficiency_met = (
                _score_canonical(cv, canonical, min_prof, cap)
            )
            requirement_sum += skill_score
            details.append(SkillScoreDetail(
                canonical=canonical,
                evidence=evidence,
                months_used=months_used,
                months_capped=months_capped,
                proficiency_met=proficiency_met,
                score_contribution=round(skill_score, 4),
            ))

        for group in resolved.or_groups:
            group_name = group.get('group_name') or 'skill_or_group'
            label = f'or:{group_name}'
            best_score = 0.0
            best_evidence = 'missing'
            best_months = 0
            best_capped = 0
            best_prof_met = False

            if or_group_satisfied(group, cv.proven_skills, cv.declared_only_skills):
                for branch in group.get('options') or []:
                    for canonical in branch:
                        sc, ev, mu, mc, pm = _score_canonical(cv, canonical, None, cap)
                        if sc > best_score:
                            best_score = sc
                            best_evidence = ev
                            best_months = mu
                            best_capped = mc
                            best_prof_met = pm
                if best_score <= 0:
                    best_score = DECLARED_ONLY_SCORE_FACTOR
                    best_evidence = 'declared_only'
            requirement_sum += best_score
            details.append(SkillScoreDetail(
                canonical=label,
                evidence=best_evidence,
                months_used=best_months,
                months_capped=best_capped,
                proficiency_met=best_prof_met,
                score_contribution=round(best_score, 4),
            ))

        if unit_count > 0:
            must_have_score = (requirement_sum / unit_count) * 100.0
        else:
            must_have_score = 100.0

        nice_proven = 0
        for skill in nice_to_have:
            canonical = skill.get('canonical') or ''
            if cv_has_canonical(cv.proven_skills, cv.declared_only_skills, canonical):
                if canonical in cv.proven_skills:
                    nice_proven += 1

        if nice_to_have:
            nice_score = (nice_proven / len(nice_to_have)) * 100.0
        else:
            nice_score = 0.0

        s_tech = (
            must_have_score * MUST_HAVE_WEIGHT_IN_TECH
            + nice_score * NICE_TO_HAVE_WEIGHT_IN_TECH
        )

        return round(max(0.0, min(100.0, s_tech)), 2), details