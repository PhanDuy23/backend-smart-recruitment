"""EducationScorer — tính S_edu: học vấn (0–100).

Điểm cơ sở từ bậc học, cộng thêm bonus chuyên ngành và GPA.
"""

from __future__ import annotations

from decimal import Decimal

from modules.cv.application.services.tech_major_match import is_tech_field_of_study
from modules.scoring.domain.constants import DEFAULT_SCORE_NO_EDUCATION
from modules.scoring.domain.interfaces import IEducationScorer
from modules.scoring.domain.models import CvScoringContext, JdScoringContext

_DEGREE_ORDER = ['none', 'college', 'bachelor', 'master', 'phd']

# Điểm cơ sở theo khoảng cách bậc học (jd_rank - cv_rank)
_DEGREE_BASE: dict[str, float] = {
    'above':    85.0,   # CV cao hơn JD yêu cầu
    'match':    78.0,   # Đúng bậc
    'below_1':  50.0,   # Kém 1 bậc, không strict
    'below_2+': 35.0,   # Kém 2+ bậc
}

_MAX_MAJOR_BONUS = 8.0
_TECH_MAJOR_BONUS = 8.0
_NON_TECH_MAJOR_PENALTY = 6.0
_MAX_GPA_BONUS = 8.0
_GPA_BONUS_BASE = 0.6   # normalize GPA phải > 0.6 mới được bonus


def _degree_rank(degree: str | None) -> int:
    try:
        return _DEGREE_ORDER.index((degree or 'none').lower())
    except ValueError:
        return 0


def _normalized_gpa(gpa: Decimal | float | None, gpa_scale: float | None) -> float | None:
    if gpa is None or not gpa_scale or gpa_scale <= 0:
        return None
    return float(gpa) / gpa_scale


def _best_education(educations: list[dict]) -> dict | None:
    """Lấy education có bậc học cao nhất; nếu bằng nhau lấy GPA normalized cao nhất."""
    if not educations:
        return None

    def sort_key(edu: dict):
        rank = _degree_rank(edu.get('degree'))
        gpa_norm = _normalized_gpa(edu.get('gpa'), edu.get('gpa_scale')) or 0.0
        return (rank, gpa_norm)

    return max(educations, key=sort_key)


class EducationScorer(IEducationScorer):

    def score(
        self,
        cv: CvScoringContext,
        jd: JdScoringContext,
    ) -> tuple[float, dict]:

        # JD không yêu cầu học vấn
        if jd.required_degree == 'none' and not jd.preferred_majors:
            return DEFAULT_SCORE_NO_EDUCATION, {
                'best_degree_found': 'n/a',
                'degree_meets_requirement': True,
                'major_matched': False,
                'gpa_normalized': None,
                'edu_summary': 'JD không yêu cầu học vấn.',
            }

        best = _best_education(cv.educations)

        if best is None:
            return _DEGREE_BASE['below_2+'], {
                'best_degree_found': 'none',
                'degree_meets_requirement': False,
                'major_matched': False,
                'gpa_normalized': None,
                'edu_summary': 'CV không có thông tin học vấn.',
            }

        cv_rank = _degree_rank(best.get('degree'))
        jd_rank = _degree_rank(jd.required_degree)
        diff = jd_rank - cv_rank

        if diff < 0:
            degree_score = _DEGREE_BASE['above']
        elif diff == 0:
            degree_score = _DEGREE_BASE['match']
        elif diff == 1:
            degree_score = _DEGREE_BASE['below_1']
        else:
            degree_score = _DEGREE_BASE['below_2+']

        degree_meets = diff <= 0

        # ── Major bonus ───────────────────────────────────────────────────────
        field_lower = (best.get('field_of_study') or '').lower()
        is_tech = bool(best.get('is_tech_major')) or is_tech_field_of_study(
            best.get('field_of_study'),
            best.get('degree'),
        )
        major_matched = False
        major_bonus = 0.0

        if jd.preferred_majors and field_lower:
            if any(m in field_lower or field_lower in m for m in jd.preferred_majors):
                major_bonus = _MAX_MAJOR_BONUS
                major_matched = True
            elif is_tech:
                major_bonus = _TECH_MAJOR_BONUS
            else:
                major_bonus = -_NON_TECH_MAJOR_PENALTY
        elif is_tech:
            major_bonus = _TECH_MAJOR_BONUS
        else:
            major_bonus = -_NON_TECH_MAJOR_PENALTY

        # ── GPA bonus ─────────────────────────────────────────────────────────
        gpa_norm = _normalized_gpa(best.get('gpa'), best.get('gpa_scale'))
        gpa_bonus = 0.0
        if gpa_norm is not None:
            raw_bonus = (gpa_norm - _GPA_BONUS_BASE) * 25.0
            gpa_bonus = round(min(max(raw_bonus, 0.0), _MAX_GPA_BONUS), 2)

        s_edu = degree_score + major_bonus + gpa_bonus

        summary_parts = [
            f"{best.get('degree', 'none')} "
            f"({'✓' if degree_meets else '✗'} vs {jd.required_degree})",
        ]
        if major_matched:
            summary_parts.append(f"major ✓ (+{major_bonus})")
        elif is_tech:
            summary_parts.append(f"ngành CNTT (+{major_bonus})")
        elif major_bonus < 0:
            summary_parts.append(f"non-tech major ({major_bonus})")
        if gpa_norm is not None:
            summary_parts.append(f"GPA {gpa_norm:.2f} → +{gpa_bonus}")

        return round(max(0.0, min(100.0, s_edu)), 2), {
            'best_degree_found': best.get('degree', 'none'),
            'degree_meets_requirement': degree_meets,
            'major_matched': major_matched,
            'gpa_normalized': round(gpa_norm, 3) if gpa_norm is not None else None,
            'edu_summary': ', '.join(summary_parts),
        }
