"""LangCertScorer — tính S_lang_cert: ngoại ngữ & chứng chỉ (0–100).

S_lang_cert = clamp(lang_score * 0.60 + cert_score * 0.40, 0, 100)

lang_score: bắt đầu 100, trừ dần nếu thiếu required lang
cert_score: 75 nếu JD không yêu cầu cert; tính từ 0 nếu có yêu cầu
"""

from __future__ import annotations

from datetime import date

from modules.scoring.domain.constants import DEFAULT_SCORE_NO_LANG_CERT
from modules.scoring.domain.interfaces import ILangCertScorer
from modules.scoring.domain.models import CvScoringContext, JdScoringContext

_LANG_LEVEL_ORDER = [
    'beginner', 'elementary', 'intermediate', 'advanced', 'fluent', 'native',
]

_LANG_WEIGHT = 0.60
_CERT_WEIGHT = 0.40

_CERT_NEUTRAL = 75.0          # điểm cert khi JD không yêu cầu
_CERT_REQUIRED_MATCH = 40.0
_CERT_REQUIRED_EXPIRED = 15.0
_CERT_PREFERRED_MATCH = 15.0
_CERT_BONUS_INDUSTRY = 5.0    # cert uy tín ngoài yêu cầu, còn hạn

_LANG_PENALTY_REQUIRED = 20.0
_LANG_BONUS_PREFERRED = 3.0
_LANG_PREFERRED_BASE = 50.0
_LANG_PREFERRED_MET = 35.0
_LANG_PREFERRED_PARTIAL = 15.0


def _lang_rank(level: str | None) -> int:
    if not level:
        return -1
    try:
        return _LANG_LEVEL_ORDER.index(level.lower())
    except ValueError:
        return -1


def _is_cert_expired(cert: dict) -> bool:
    exp = cert.get('expiration_date')
    if exp is None:
        return False
    if isinstance(exp, date):
        return exp < date.today()
    if isinstance(exp, str):
        try:
            return date.fromisoformat(exp) < date.today()
        except ValueError:
            return False
    return False


def _cert_name_match(cv_cert_name: str, jd_cert_name: str) -> bool:
    """Fuzzy match: JD cert name là substring của CV cert name hoặc ngược lại."""
    a = cv_cert_name.lower()
    b = jd_cert_name.lower()
    return b in a or a in b


class LangCertScorer(ILangCertScorer):

    def score(
        self,
        cv: CvScoringContext,
        jd: JdScoringContext,
    ) -> tuple[float, dict]:

        has_lang_req = any(
            lr.get('requirement_type') not in (None, 'none')
            for lr in jd.languages
        )
        has_cert_req = bool(jd.cert_required or jd.cert_preferred)

        if not has_lang_req and not has_cert_req:
            return DEFAULT_SCORE_NO_LANG_CERT, {
                'lang_details': [],
                'cert_matched': [],
                'cert_expired': [],
                'lang_cert_summary': 'JD không yêu cầu ngoại ngữ hay chứng chỉ.',
            }

        # ── Language scoring ──────────────────────────────────────────────────
        has_required_lang = any(
            (lr.get('requirement_type') or 'none') == 'required' for lr in jd.languages
        )
        lang_score = 100.0 if has_required_lang else (
            _LANG_PREFERRED_BASE if has_lang_req else 100.0
        )
        lang_details: list[dict] = []

        for lang_req in jd.languages:
            req_type = lang_req.get('requirement_type') or 'none'
            if req_type == 'none':
                continue

            lang_name = (lang_req.get('language') or '').lower()
            jd_rank = _lang_rank(lang_req.get('min_level'))

            # Tìm mức tốt nhất của ngôn ngữ này trong CV
            cv_rank = -1
            cv_level_found = None
            for cv_lang in cv.languages:
                name = (cv_lang.get('language_name') or cv_lang.get('language') or '').lower()
                if lang_name in name or name in lang_name:
                    r = _lang_rank(cv_lang.get('proficiency'))
                    if r > cv_rank:
                        cv_rank = r
                        cv_level_found = cv_lang.get('proficiency')

            met = cv_rank >= jd_rank if jd_rank >= 0 else cv_rank >= 0

            if req_type == 'required' and not met:
                lang_score -= _LANG_PENALTY_REQUIRED
            elif req_type.startswith('preferred'):
                if has_required_lang:
                    if met:
                        lang_score += _LANG_BONUS_PREFERRED
                elif met:
                    lang_score += _LANG_PREFERRED_MET
                elif cv_rank >= 0:
                    lang_score += _LANG_PREFERRED_PARTIAL

            lang_details.append({
                'language': lang_name,
                'requirement_type': req_type,
                'required_level': lang_req.get('min_level'),
                'cv_level': cv_level_found,
                'met': met,
            })

        lang_score = max(0.0, min(100.0, lang_score))

        # ── Certificate scoring ───────────────────────────────────────────────
        if not has_cert_req:
            cert_score = _CERT_NEUTRAL
            cert_matched: list[str] = []
            cert_expired: list[str] = []
        else:
            cert_score = 0.0
            cert_matched = []
            cert_expired = []

            # Required certs
            for req_name in jd.cert_required:
                for cv_cert in cv.certificates:
                    cv_name = cv_cert.get('name') or ''
                    if _cert_name_match(cv_name, req_name):
                        if _is_cert_expired(cv_cert):
                            cert_score += _CERT_REQUIRED_EXPIRED
                            cert_expired.append(cv_name)
                        else:
                            cert_score += _CERT_REQUIRED_MATCH
                            cert_matched.append(cv_name)
                        break

            # Preferred certs
            matched_names = set(cert_matched + cert_expired)
            for pref_name in jd.cert_preferred:
                for cv_cert in cv.certificates:
                    cv_name = cv_cert.get('name') or ''
                    if cv_name in matched_names:
                        continue
                    if _cert_name_match(cv_name, pref_name):
                        if not _is_cert_expired(cv_cert):
                            cert_score += _CERT_PREFERRED_MATCH
                            cert_matched.append(cv_name)
                        break

            # Bonus: cert uy tín ngoài yêu cầu, còn hạn
            required_set = {n.lower() for n in jd.cert_required + jd.cert_preferred}
            for cv_cert in cv.certificates:
                cv_name = cv_cert.get('name') or ''
                if cv_cert.get('credibility_tier') == 'industry_recognized':
                    if not _is_cert_expired(cv_cert):
                        already_counted = any(
                            _cert_name_match(cv_name, r) for r in required_set
                        )
                        if not already_counted:
                            cert_score += _CERT_BONUS_INDUSTRY

            cert_score = max(0.0, min(100.0, cert_score))

        s_lang_cert = _LANG_WEIGHT * lang_score + _CERT_WEIGHT * cert_score

        summary = (
            f"lang={lang_score:.1f}, cert={cert_score:.1f} "
            f"→ {s_lang_cert:.1f}"
        )

        return round(max(0.0, min(100.0, s_lang_cert)), 2), {
            'lang_details': lang_details,
            'cert_matched': cert_matched,
            'cert_expired': cert_expired,
            'lang_cert_summary': summary,
        }
