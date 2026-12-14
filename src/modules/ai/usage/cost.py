"""Ước lượng chi phí Gemini từ số token (tùy cấu hình giá trên env)."""

from __future__ import annotations

from core.config import ExtractionConfig


def estimate_cost_usd(
    *,
    prompt_tokens: int | None,
    candidates_tokens: int | None,
    config: ExtractionConfig,
) -> float | None:
    """Trả về USD nếu có token và đã cấu hình giá; ngược lại None."""
    in_rate = config.input_token_usd_per_million
    out_rate = config.output_token_usd_per_million
    if in_rate <= 0 and out_rate <= 0:
        return None
    prompt = prompt_tokens or 0
    output = candidates_tokens or 0
    if prompt == 0 and output == 0:
        return None
    cost = 0.0
    if in_rate > 0 and prompt > 0:
        cost += prompt * in_rate / 1_000_000
    if out_rate > 0 and output > 0:
        cost += output * out_rate / 1_000_000
    return round(cost, 6)


def enrich_totals_with_cost(
    totals: dict,
    *,
    config: ExtractionConfig,
) -> dict:
    """Thêm ``estimated_cost_usd`` vào dict totals (không mutate nếu không tính được)."""
    out = dict(totals)
    cost = estimate_cost_usd(
        prompt_tokens=out.get('prompt_tokens'),
        candidates_tokens=out.get('candidates_tokens'),
        config=config,
    )
    if cost is not None:
        out['estimated_cost_usd'] = cost
    return out