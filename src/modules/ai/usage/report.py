"""Đọc block llm/timing từ cv_files.extraction_report."""

from __future__ import annotations

from typing import Any

from core.config import ExtractionConfig
from modules.ai.usage.cost import enrich_totals_with_cost


def gemini_usage_from_extraction_report(
    report: dict[str, Any] | None,
    *,
    config: ExtractionConfig,
) -> dict[str, Any] | None:
    """Chuẩn hóa ``llm`` + ``timing``; None nếu chưa có dữ liệu Gemini."""
    if not report:
        return None
    llm = report.get('llm')
    if not isinstance(llm, dict) or not llm.get('calls'):
        return None
    totals = llm.get('totals')
    if isinstance(totals, dict):
        totals = enrich_totals_with_cost(totals, config=config)
    timing = report.get('timing')
    return {
        'model': llm.get('model'),
        'recorded_at': llm.get('recorded_at'),
        'calls': llm.get('calls'),
        'totals': totals,
        'timing': timing if isinstance(timing, dict) else None,
    }