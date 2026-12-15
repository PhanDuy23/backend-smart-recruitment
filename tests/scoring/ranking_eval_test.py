from pathlib import Path

from modules.scoring.evaluation.ranking_eval import evaluate_ranking_fixture

FIXTURE = Path(__file__).resolve().parents[1] / 'fixtures/scoring/sample_ranking_eval.json'


def test_sample_ranking_fixture_orders_strong_candidate_first() -> None:
    report = evaluate_ranking_fixture(FIXTURE, k=3)
    ranking = report['ranking']
    assert ranking[0]['cv_id'] == '11111111-1111-1111-1111-111111111111'
    assert ranking[0]['final_score'] >= ranking[-1]['final_score']
    assert report['metrics']['ndcg@3'] > 0.5
    assert report['explainability_violations'] == []