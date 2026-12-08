"""Gộp timing và LLM usage vào cv_files.extraction_report."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any


def _sum_optional(values: list[int | None]) -> int | None:
    nums = [v for v in values if v is not None]
    return sum(nums) if nums else None


def merge_llm_calls(calls: list[dict[str, Any]], *, model: str | None) -> dict[str, Any]:
    """Build ``llm`` block with per-call rows and rolled-up totals."""
    if not calls:
        return {}
    resolved_model = model or ''
    block: dict[str, Any] = {
        'model': resolved_model,
        'calls': calls,
        'totals': {
            'duration_ms': round(
                sum(float(c.get('duration_ms') or 0) for c in calls),
                1,
            ),
            'prompt_tokens': _sum_optional(
                [c.get('prompt_tokens') for c in calls]
            ),
            'candidates_tokens': _sum_optional(
                [c.get('candidates_tokens') for c in calls]
            ),
            'total_tokens': _sum_optional([c.get('total_tokens') for c in calls]),
        },
    }
    block['recorded_at'] = datetime.now(UTC).isoformat()
    return block


def apply_extraction_metrics(
    report: dict[str, Any],
    *,
    llm_calls: list[dict[str, Any]] | None = None,
    model: str | None = None,
    timing: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a new report dict with ``timing`` and/or ``llm`` merged in."""
    out = dict(report)
    if timing:
        existing_timing = dict(out.get('timing') or {})
        existing_timing.update(timing)
        out['timing'] = existing_timing
    if llm_calls:
        llm_block = merge_llm_calls(llm_calls, model=model)
        if llm_block:
            out['llm'] = llm_block
    return out