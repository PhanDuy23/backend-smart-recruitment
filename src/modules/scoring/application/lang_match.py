"""Ghép yêu cầu ngôn ngữ JD với dòng ngoại ngữ CV (alias Tiếng Anh ↔ english, TOEIC)."""

from __future__ import annotations

import re
import unicodedata

_LANG_LEVEL_ORDER = [
    'beginner', 'elementary', 'intermediate', 'advanced', 'fluent', 'native',
]

# Chuẩn hóa tên ngôn ngữ JD (lowercase ASCII) → các biến thể trên CV
_LANGUAGE_ALIASES: dict[str, frozenset[str]] = {
    'english': frozenset({
        'english', 'eng', 'anh', 'tieng anh', 'tiếng anh', 'tienganh',
    }),
}


def _strip_accents(text: str) -> str:
    normalized = unicodedata.normalize('NFKD', text)
    return ''.join(ch for ch in normalized if not unicodedata.combining(ch))


def _normalize_name(text: str) -> str:
    raw = (text or '').strip().lower()
    if not raw:
        return ''
    return _strip_accents(raw)


def jd_language_matches_cv_name(jd_language: str, cv_language_name: str) -> bool:
    """JD thường lưu ``english``; CV extract/UI thường là ``Tiếng Anh``."""
    jd_norm = _normalize_name(jd_language)
    cv_norm = _normalize_name(cv_language_name)
    if not jd_norm or not cv_norm:
        return False
    if jd_norm in cv_norm or cv_norm in jd_norm:
        return True
    aliases = _LANGUAGE_ALIASES.get(jd_norm)
    if aliases and (cv_norm in aliases or any(a in cv_norm for a in aliases)):
        return True
    if jd_norm == 'english' and _text_mentions_english_cert(cv_language_name):
        return True
    return False


def _text_mentions_english_cert(*parts: str | None) -> bool:
    combined = ' '.join((p or '') for p in parts).lower()
    return any(
        token in combined
        for token in ('toeic', 'ielts', 'toefl', 'pte', 'cambridge', 'bec')
    )


def lang_rank(level: str | None) -> int:
    if not level:
        return -1
    try:
        return _LANG_LEVEL_ORDER.index(level.lower())
    except ValueError:
        return -1


def effective_lang_rank(cv_lang: dict) -> int:
    """Proficiency + TOEIC/IELTS trong certificate hoặc tên dòng."""
    rank = lang_rank(cv_lang.get('proficiency'))
    name = cv_lang.get('language_name') or cv_lang.get('language') or ''
    cert = cv_lang.get('certificate') or ''
    combined = f'{name} {cert}'.lower()
    if 'toeic' in combined:
        match = re.search(r'(\d{3,4})', combined)
        if match:
            toeic = int(match.group(1))
            if toeic >= 750:
                rank = max(rank, lang_rank('advanced'))
            elif toeic >= 600:
                rank = max(rank, lang_rank('intermediate'))
            elif toeic >= 450:
                rank = max(rank, lang_rank('elementary'))
    return rank


def best_cv_lang_rank_for_requirement(
    jd_language: str,
    cv_languages: list[dict],
) -> int:
    best = -1
    for cv_lang in cv_languages:
        name = cv_lang.get('language_name') or cv_lang.get('language') or ''
        if not jd_language_matches_cv_name(jd_language, name):
            cert = cv_lang.get('certificate') or ''
            if not (
                _normalize_name(jd_language) == 'english'
                and _text_mentions_english_cert(name, cert)
            ):
                continue
        r = effective_lang_rank(cv_lang)
        if r > best:
            best = r
    return best