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

_FOCUS_SKILL_HINTS: dict[str, frozenset[str]] = {
    'api design': frozenset({
        'rest', 'restful', 'fastapi', 'graphql', 'openapi', 'swagger',
    }),
    'database optimization': frozenset({
        'postgresql', 'mysql', 'sql', 'redis', 'mongodb', 'query',
    }),
    'ci/cd': frozenset({'cicd', 'jenkins', 'github_actions', 'gitlab_ci'}),
    'devops': frozenset({'docker', 'kubernetes', 'k8s', 'terraform', 'ansible'}),
    'microservices': frozenset({'microservices', 'grpc', 'kafka', 'rabbitmq'}),
    'message queue': frozenset({'kafka', 'rabbitmq', 'redis', 'sqs'}),
    'background jobs': frozenset({'hangfire', 'celery', 'sidekiq', 'bull'}),
    'testing': frozenset({'pytest', 'jest', 'junit', 'selenium'}),
}


def _focus_match_points(
    focus_key: str,
    cv_focus: set[str],
    cv_skills: set[str],
) -> float:
    if focus_key in cv_focus:
        return 1.0
    hints = _FOCUS_SKILL_HINTS.get(focus_key, frozenset())
    if hints and (cv_skills & hints):
        return 0.5
    return 0.0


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
                'focus_partial': [],
                'focus_missing': [],
                'domain_match_ratio': 1.0,
                'focus_match_ratio': 1.0,
            }

        cv_domains = {d.lower() for d in cv.all_domains}
        cv_focus = {f.lower() for f in cv.all_technical_focus}
        cv_skills = set(cv.proven_skills.keys()) | cv.declared_only_skills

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
            matched_focus: list[str] = []
            partial_focus: list[str] = []
            missing_focus: list[str] = []
            focus_points = 0.0
            for f in jd_focus_lower:
                pts = _focus_match_points(f, cv_focus, cv_skills)
                focus_points += pts
                if pts >= 1.0:
                    matched_focus.append(f)
                elif pts > 0:
                    partial_focus.append(f)
                else:
                    missing_focus.append(f)
            focus_match = focus_points / len(jd_focus_lower)
        else:
            matched_focus = []
            partial_focus = []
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
            'focus_partial': partial_focus,
            'focus_missing': missing_focus,
            'domain_match_ratio': round(domain_match, 4),
            'focus_match_ratio': round(focus_match, 4),
        }

        return round(max(0.0, min(100.0, s_domain)), 2), detail
