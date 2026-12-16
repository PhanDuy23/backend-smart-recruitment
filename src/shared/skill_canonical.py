"""Chuẩn hóa canonical kỹ năng dùng chung JD extract, CV enrich và scoring."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

_DATA_FILE = Path(__file__).resolve().parent / 'data' / 'skill_synonyms.json'
_PAREN = re.compile(r'\s*\([^)]*\)')
_LEVEL_SUFFIX = re.compile(
    r'\s+(cơ bản|co ban|basic|nâng cao|nang cao|advanced)$',
    re.IGNORECASE,
)

# Token LLM/JD hay sinh lệch so với vocabulary CV (rest_api, html, css).
_CANONICAL_COLLAPSE: dict[str, str] = {
    'restfulapi': 'rest_api',
    'rest_api': 'rest_api',
    'restapi': 'rest_api',
    'rest': 'rest_api',
    'html5': 'html',
    'html_5': 'html',
    'css3': 'css',
    'css_3': 'css',
    'vuejs': 'vue',
    'nuxt': 'nuxtjs',
    'reduxtoolkit': 'redux',
    'redux_toolkit': 'redux',
}


@lru_cache(maxsize=1)
def load_skill_synonyms() -> dict[str, str]:
    with _DATA_FILE.open(encoding='utf-8') as handle:
        raw = json.load(handle)
    raw.pop('_comment', None)
    return {str(k).lower(): str(v) for k, v in raw.items() if k != '_comment'}


def _collapse(canonical: str) -> str:
    return _CANONICAL_COLLAPSE.get(canonical, canonical)


def resolve_skill_canonical(
    token: str,
    synonyms: dict[str, str] | None = None,
) -> str:
    """Map raw/LLM/JD token về canonical CV (restfulapi → rest_api, html5 → html)."""
    raw = (token or '').strip().lower()
    if not raw:
        return ''
    syn = synonyms if synonyms is not None else load_skill_synonyms()

    candidates = [raw]
    no_paren = _PAREN.sub('', raw).strip()
    if no_paren and no_paren not in candidates:
        candidates.append(no_paren)
    no_level = _LEVEL_SUFFIX.sub('', no_paren or raw).strip()
    if no_level and no_level not in candidates:
        candidates.append(no_level)

    expanded: list[str] = []
    for item in candidates:
        expanded.append(item)
        expanded.append(item.replace('_', ' '))
        expanded.append(item.replace(' ', '_'))
        expanded.append(item.replace('-', ' '))
        expanded.append(item.replace('-', '_'))

    seen: set[str] = set()
    for key in expanded:
        if not key or key in seen:
            continue
        seen.add(key)
        mapped = syn.get(key)
        if mapped:
            return _collapse(mapped)

    collapsed = _PAREN.sub('', raw).strip()
    collapsed = collapsed.replace('-', '_').replace(' ', '_')
    collapsed = _LEVEL_SUFFIX.sub('', collapsed).strip('_')
    return _collapse(collapsed)
