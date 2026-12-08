"""Tests extraction_report LLM merge helper."""

from modules.cv.application.services.extraction_report_llm import (
    apply_extraction_metrics,
    merge_llm_calls,
)


def test_merge_llm_calls_totals() -> None:
    calls = [
        {
            'operation': 'cv_profile',
            'duration_ms': 1000.0,
            'prompt_tokens': 100,
            'candidates_tokens': 50,
            'total_tokens': 150,
        },
        {
            'operation': 'cv_depth',
            'duration_ms': 500.0,
            'prompt_tokens': 80,
            'candidates_tokens': 20,
            'total_tokens': 100,
        },
    ]
    block = merge_llm_calls(calls, model='gemini-2.5-flash')
    assert block['model'] == 'gemini-2.5-flash'
    assert len(block['calls']) == 2
    assert block['totals']['duration_ms'] == 1500.0
    assert block['totals']['prompt_tokens'] == 180
    assert block['totals']['total_tokens'] == 250
    assert 'recorded_at' in block


def test_apply_extraction_metrics_preserves_existing_keys() -> None:
    report = {'stage': 'extracting', 'ocr': {'needs_review': False}}
    out = apply_extraction_metrics(
        report,
        llm_calls=[
            {
                'operation': 'cv_profile',
                'duration_ms': 1.0,
                'prompt_tokens': 1,
                'candidates_tokens': 1,
                'total_tokens': 2,
            }
        ],
        model='test-model',
        timing={'parse_ms': 12.5},
    )
    assert out['stage'] == 'extracting'
    assert out['ocr'] == {'needs_review': False}
    assert out['timing']['parse_ms'] == 12.5
    assert out['llm']['totals']['total_tokens'] == 2