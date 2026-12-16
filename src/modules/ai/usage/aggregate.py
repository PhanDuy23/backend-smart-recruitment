"""Gom metrics LLM theo operation (cv_profile, cv_depth, …)."""

from __future__ import annotations

from typing import Any

from core.config import ExtractionConfig
from modules.ai.usage.cost import enrich_totals_with_cost
CV_PROFILE_OPERATION = 'cv_profile'
CV_DEPTH_OPERATION = 'cv_depth'
COMPARE_OPERATIONS = (CV_PROFILE_OPERATION, CV_DEPTH_OPERATION)


def _sum_optional(values: list[int | None]) -> int | None:
    nums = [v for v in values if v is not None]
    return sum(nums) if nums else None


def rollup_calls_by_operation(
    calls: list[dict[str, Any]],
    *,
    config: ExtractionConfig,
) -> dict[str, dict[str, Any]]:
    """Tổng duration/token theo ``operation``; thêm cost nếu cấu hình giá."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for call in calls:
        op = call.get('operation')
        if not isinstance(op, str) or not op:
            continue
        groups.setdefault(op, []).append(call)

    out: dict[str, dict[str, Any]] = {}
    for op, rows in groups.items():
        totals = {
            'duration_ms': round(
                sum(float(r.get('duration_ms') or 0) for r in rows),
                1,
            ),
            'prompt_tokens': _sum_optional([r.get('prompt_tokens') for r in rows]),
            'candidates_tokens': _sum_optional(
                [r.get('candidates_tokens') for r in rows]
            ),
            'total_tokens': _sum_optional([r.get('total_tokens') for r in rows]),
        }
        out[op] = enrich_totals_with_cost(totals, config=config)
    return out


def compare_operations_view(
    by_operation: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any] | None]:
    """Luôn trả ``cv_profile`` và ``cv_depth`` (None nếu chưa gọi)."""
    return {
        CV_PROFILE_OPERATION: by_operation.get(CV_PROFILE_OPERATION),
        CV_DEPTH_OPERATION: by_operation.get(CV_DEPTH_OPERATION),
    }


def by_operation_from_calls(
    calls: list[dict[str, Any]],
    *,
    config: ExtractionConfig,
) -> dict[str, dict[str, Any] | None]:
    rolled = rollup_calls_by_operation(calls, config=config)
    return compare_operations_view(rolled)


def merge_operation_rollups(
    *rollups: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Cộng rollup từ nhiều file / batch."""
    merged: dict[str, list[dict[str, Any]]] = {}
    for rollup in rollups:
        for op, totals in rollup.items():
            merged.setdefault(op, []).append(totals)

    out: dict[str, dict[str, Any]] = {}
    for op, totals_list in merged.items():
        duration = sum(float(t.get('duration_ms') or 0) for t in totals_list)
        out[op] = {
            'duration_ms': round(duration, 1),
            'prompt_tokens': _sum_optional(
                [t.get('prompt_tokens') for t in totals_list]
            ),
            'candidates_tokens': _sum_optional(
                [t.get('candidates_tokens') for t in totals_list]
            ),
            'total_tokens': _sum_optional(
                [t.get('total_tokens') for t in totals_list]
            ),
        }
    return out


def finalize_operation_rollups(
    rollups: dict[str, dict[str, Any]],
    *,
    config: ExtractionConfig,
) -> dict[str, dict[str, Any]]:
    return {
        op: enrich_totals_with_cost(dict(totals), config=config)
        for op, totals in rollups.items()
    }