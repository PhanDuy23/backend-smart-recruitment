"""HardFilter — kiểm tra điều kiện knockout trước khi tính điểm.

Nếu disqualified=True, pipeline dừng sớm và không tính FinalScore.
Khác với penalty: penalty vẫn cho điểm (dù thấp); hard filter là nhị phân.
"""

from __future__ import annotations

from modules.scoring.domain.interfaces import IHardFilter
from modules.scoring.domain.models import CvScoringContext, JdScoringContext

_DEGREE_ORDER = ['none', 'college', 'bachelor', 'master', 'phd']


def _best_degree_rank(educations: list[dict]) -> int:
    """Trả về rank bậc học cao nhất trong CV (0 = none)."""
    best = 0
    for edu in educations:
        degree = (edu.get('degree') or '').lower()
        try:
            rank = _DEGREE_ORDER.index(degree)
        except ValueError:
            rank = 0
        if rank > best:
            best = rank
    return best


class HardFilter(IHardFilter):
    """Implement IHardFilter — knockout rule trước scoring."""

    def check(
        self,
        cv: CvScoringContext,
        jd: JdScoringContext,
    ) -> tuple[bool, list[str]]:
        reasons: list[str] = []

        # 1. Education is_strict: CV bậc < required_degree
        if jd.education_is_strict and jd.required_degree != 'none':
            try:
                jd_rank = _DEGREE_ORDER.index(jd.required_degree)
            except ValueError:
                jd_rank = 0

            cv_rank = _best_degree_rank(cv.educations)

            if cv_rank < jd_rank:
                required_label = jd.required_degree
                cv_label = _DEGREE_ORDER[cv_rank] if cv_rank < len(_DEGREE_ORDER) else 'none'
                reasons.append(
                    f'Yêu cầu bằng {required_label} (bắt buộc), '
                    f'ứng viên chỉ có {cv_label}.'
                )

        disqualified = len(reasons) > 0
        return disqualified, reasons
