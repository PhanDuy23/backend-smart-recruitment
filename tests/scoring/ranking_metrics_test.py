import math

from modules.scoring.evaluation.ranking_metrics import (
    dcg_at_k,
    kendall_tau,
    mean_reciprocal_rank,
    ndcg_at_k,
    spearman_rank_correlation,
)


def test_ndcg_perfect_ranking() -> None:
    relevances = [3.0, 2.0, 1.0, 0.0]
    assert ndcg_at_k(relevances, relevances, 4) == 1.0


def test_mrr_finds_first_relevant() -> None:
    assert mean_reciprocal_rank([0.0, 2.0, 1.0], positive_threshold=2.0) == 0.5


def test_spearman_perfect_correlation() -> None:
    scores = [90.0, 70.0, 50.0]
    rels = [3.0, 2.0, 1.0]
    rho = spearman_rank_correlation(scores, rels)
    assert rho is not None
    assert math.isclose(rho, 1.0, abs_tol=1e-6)


def test_kendall_tau_inverse() -> None:
    scores = [10.0, 20.0, 30.0]
    rels = [3.0, 2.0, 1.0]
    tau = kendall_tau(scores, rels)
    assert tau is not None
    assert tau < 0


def test_dcg_at_k_zero_when_empty() -> None:
    assert dcg_at_k([], 5) == 0.0