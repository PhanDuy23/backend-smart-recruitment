"""DomainScorer — tính S_domain: độ phù hợp domain & technical focus (0–100).

Rule-based thuần — không dùng vector/embedding:
  S_domain = 100 * (0.60 * domain_match + 0.40 * focus_match)

domain_match = tỷ lệ domain JD được khớp trong CV (set intersection / len JD)
focus_match  = tỷ lệ technical_focus JD được khớp trong CV
"""

from __future__ import annotations

from modules.scoring.domain.constants import (
    DEFAULT_SCORE_NO_DOMAIN,
    DOMAIN_MATCH_WEIGHT,
    FOCUS_MATCH_WEIGHT,
)
from modules.scoring.domain.interfaces import IDomainScorer
from modules.scoring.domain.models import CvScoringContext, JdScoringContext


class DomainScorer(IDomainScorer):

    def score(
        self,
        cv: CvScoringContext,
        jd: JdScoringContext,
    ) -> tuple[float, dict]:

        has_domain_req = bool(jd.domains)
        has_focus_req = bool(jd.technical_focus)

        # Không có yêu cầu nào → trả điểm mặc định trung lập
        if not has_domain_req and not has_focus_req:
            return DEFAULT_SCORE_NO_DOMAIN, {
                'domain_matched': [],
                'domain_missing': [],
                'focus_matched': [],
                'focus_missing': [],
                'domain_match_ratio': 1.0,
                'focus_match_ratio': 1.0,
            }

        cv_domains = {d.lower() for d in cv.all_domains}
        cv_focus = {f.lower() for f in cv.all_technical_focus}

        # ── Domain match ──────────────────────────────────────────────────────
        if has_domain_req:
            jd_domains_lower = [d.lower() for d in jd.domains]
            matched_domains = [d for d in jd_domains_lower if d in cv_domains]
            missing_domains = [d for d in jd_domains_lower if d not in cv_domains]
            domain_match = len(matched_domains) / len(jd_domains_lower)
        else:
            # JD không yêu cầu domain → sub-metric này = 1.0 (không penalise)
            matched_domains = []
            missing_domains = []
            domain_match = 1.0

        # ── Focus match ───────────────────────────────────────────────────────
        if has_focus_req:
            jd_focus_lower = [f.lower() for f in jd.technical_focus]
            matched_focus = [f for f in jd_focus_lower if f in cv_focus]
            missing_focus = [f for f in jd_focus_lower if f not in cv_focus]
            focus_match = len(matched_focus) / len(jd_focus_lower)
        else:
            matched_focus = []
            missing_focus = []
            focus_match = 1.0

        s_domain = 100.0 * (
            DOMAIN_MATCH_WEIGHT * domain_match
            + FOCUS_MATCH_WEIGHT * focus_match
        )

        detail = {
            'domain_matched': matched_domains,
            'domain_missing': missing_domains,
            'focus_matched': matched_focus,
            'focus_missing': missing_focus,
            'domain_match_ratio': round(domain_match, 4),
            'focus_match_ratio': round(focus_match, 4),
        }

        return round(max(0.0, min(100.0, s_domain)), 2), detail
