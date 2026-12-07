"""TechSkillsScorer — tính S_tech: độ khớp kỹ năng kỹ thuật (0–100).

Phân biệt 3 mức bằng chứng:
  proven        → kỹ năng xuất hiện trong work_experiences / projects
  declared_only → chỉ liệt kê trong skills[], không có bằng chứng thực tế
  missing       → không có ở cả hai
"""

from __future__ import annotations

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


class TechSkillsScorer(ITechSkillsScorer):

    def score(
        self,
        cv: CvScoringContext,
        jd: JdScoringContext,
    ) -> tuple[float, list[SkillScoreDetail]]:

        must_have = jd.must_have_skills
        nice_to_have = jd.nice_to_have_skills

        # Edge case: JD không yêu cầu kỹ năng nào
        if not must_have and not nice_to_have:
            return DEFAULT_SCORE_NO_SKILLS, []

        cap = _months_cap(jd.level)
        details: list[SkillScoreDetail] = []

        # ── Must-have ────────────────────────────────────────────────────────
        must_have_sum = 0.0

        for skill in must_have:
            canonical = skill.get('canonical') or ''
            min_prof = skill.get('min_proficiency')  # None | 'basic' | 'working' | 'strong'

            months_used = cv.proven_skills.get(canonical, 0)
            months_capped = min(months_used, cap)
            prof_factor = _PROFICIENCY_FACTOR.get(min_prof, 0.70)

            if canonical in cv.proven_skills:
                evidence = 'proven'
                # Điểm tăng tuyến tính từ 0 → prof_factor theo tháng sử dụng
                raw = prof_factor * (months_capped / cap) if cap > 0 else prof_factor
                # Đảm bảo ứng viên proven nhưng months=0 vẫn có điểm cơ bản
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

            # Đóng góp vào must_have_sum (mỗi skill ngang nhau = 1 unit)
            must_have_sum += skill_score

            details.append(SkillScoreDetail(
                canonical=canonical,
                evidence=evidence,
                months_used=months_used,
                months_capped=months_capped,
                proficiency_met=proficiency_met,
                score_contribution=round(skill_score, 4),
            ))

        # Chuẩn hóa must_have về [0, 100]
        if must_have:
            must_have_score = (must_have_sum / len(must_have)) * 100.0
        else:
            must_have_score = 100.0  # không có must_have → không thể thiếu

        # ── Nice-to-have ─────────────────────────────────────────────────────
        nice_proven = 0
        for skill in nice_to_have:
            canonical = skill.get('canonical') or ''
            if canonical in cv.proven_skills:
                nice_proven += 1

        if nice_to_have:
            nice_score = (nice_proven / len(nice_to_have)) * 100.0
        else:
            nice_score = 0.0  # không có nice-to-have → không cộng thêm

        # ── Tổng hợp ─────────────────────────────────────────────────────────
        s_tech = (
            must_have_score * MUST_HAVE_WEIGHT_IN_TECH
            + nice_score * NICE_TO_HAVE_WEIGHT_IN_TECH
        )

        return round(max(0.0, min(100.0, s_tech)), 2), details
