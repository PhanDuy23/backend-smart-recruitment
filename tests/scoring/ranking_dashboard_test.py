from pathlib import Path

from modules.scoring.evaluation.ranking_dashboard import build_ranking_eval_dashboard
from modules.scoring.evaluation.ranking_eval import evaluate_ranking_fixture

FIXTURE = Path(__file__).resolve().parents[1] / 'fixtures/scoring/sample_ranking_eval.json'


def test_ranking_dashboard_includes_rank_delta() -> None:
    report = evaluate_ranking_fixture(FIXTURE, k=3)
    dash = build_ranking_eval_dashboard(report, k=3)
    assert dash['overview']['ndcg@3'] is not None
    rows = dash['ranking_comparison']
    assert len(rows) == report['cv_count']
    assert rows[0]['system_rank'] == 1
    assert 'rank_delta' in rows[0]