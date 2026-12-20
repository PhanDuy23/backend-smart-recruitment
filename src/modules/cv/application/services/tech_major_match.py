"""Nhận diện chuyên ngành CNTT từ field_of_study / degree (substring + danh sách chuẩn)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

_SRC_ROOT = Path(__file__).resolve().parents[4]
_DATA_DIR = _SRC_ROOT / 'shared' / 'data'

_MIN_SUBSTRING_LEN = 5


@lru_cache(maxsize=1)
def load_tech_majors() -> frozenset[str]:
    with (_DATA_DIR / 'tech_majors.json').open(encoding='utf-8') as handle:
        return frozenset(json.load(handle))


def is_tech_field_of_study(
    field_of_study: str | None,
    degree: str | None = None,
    *,
    tech_majors: frozenset[str] | None = None,
) -> bool:
    catalog = tech_majors if tech_majors is not None else load_tech_majors()
    field = (field_of_study or '').strip().lower()
    deg = (degree or '').strip().lower()
    if not field and not deg:
        return False
    if field in catalog or deg in catalog:
        return True
    for label in catalog:
        if len(label) < _MIN_SUBSTRING_LEN:
            continue
        if field and (label in field or field in label):
            return True
        if deg and (label in deg or deg in label):
            return True
    return False