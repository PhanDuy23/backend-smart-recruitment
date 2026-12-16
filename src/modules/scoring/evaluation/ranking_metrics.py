"""Ranking quality metrics for labeled (JD, CV list) evaluation sets."""

from __future__ import annotations

import math
from typing import Sequence


def _rank_data(relevances: Sequence[float]) -> list[tuple[int, float]]:
    """Return (rank 1-based, relevance) sorted by relevance desc (ideal order)."""
    indexed = [(i, r) for i, r in enumerate(relevances)]
    indexed.sort(key=lambda x: x[1], reverse=True)
    return [(pos + 1, relevances[i]) for pos, (i, _) in enumerate(indexed)]


def dcg_at_k(relevances: Sequence[float], k: int) -> float:
    if k <= 0:
        return 0.0
    total = 0.0
    for i, rel in enumerate(relevances[:k]):
        total += (2**rel - 1) / math.log2(i + 2)
    return total


def ndcg_at_k(predicted_relevances: Sequence[float], ideal_relevances: Sequence[float], k: int) -> float:
    """`predicted_relevances`: relevance values in **system rank order**."""
    ideal_sorted = sorted(ideal_relevances, reverse=True)
    dcg = dcg_at_k(predicted_relevances, k)
    idcg = dcg_at_k(ideal_sorted, k)
    if idcg <= 0:
        return 1.0 if dcg <= 0 else 0.0
    return dcg / idcg


def mean_reciprocal_rank(
    ranked_relevances: Sequence[float],
    *,
    positive_threshold: float = 2.0,
) -> float:
    for i, rel in enumerate(ranked_relevances):
        if rel >= positive_threshold:
            return 1.0 / (i + 1)
    return 0.0


def _average_ranks(values: Sequence[float]) -> list[float]:
    """Competition ranking (1-based) for Spearman/Kendall."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j + 2) / 2.0
        for t in range(i, j + 1):
            ranks[order[t]] = avg
        i = j + 1
    return ranks


def spearman_rank_correlation(
    system_scores: Sequence[float],
    expert_relevances: Sequence[float],
) -> float | None:
    if len(system_scores) != len(expert_relevances) or len(system_scores) < 2:
        return None
    r_sys = _average_ranks([-s for s in system_scores])
    r_exp = _average_ranks([-r for r in expert_relevances])
    n = len(r_sys)
    mean_sys = sum(r_sys) / n
    mean_exp = sum(r_exp) / n
    num = sum((a - mean_sys) * (b - mean_exp) for a, b in zip(r_sys, r_exp, strict=True))
    den_sys = math.sqrt(sum((a - mean_sys) ** 2 for a in r_sys))
    den_exp = math.sqrt(sum((b - mean_exp) ** 2 for b in r_exp))
    if den_sys == 0 or den_exp == 0:
        return None
    return num / (den_sys * den_exp)


def kendall_tau(
    system_scores: Sequence[float],
    expert_relevances: Sequence[float],
) -> float | None:
    if len(system_scores) != len(expert_relevances) or len(system_scores) < 2:
        return None
    n = len(system_scores)
    concordant = 0
    discordant = 0
    for i in range(n):
        for j in range(i + 1, n):
            sys_diff = system_scores[i] - system_scores[j]
            exp_diff = expert_relevances[i] - expert_relevances[j]
            if sys_diff == 0 or exp_diff == 0:
                continue
            if (sys_diff > 0) == (exp_diff > 0):
                concordant += 1
            else:
                discordant += 1
    denom = concordant + discordant
    if denom == 0:
        return None
    return (concordant - discordant) / denom