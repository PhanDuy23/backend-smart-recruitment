"""Gemini CV usage — parse report và ước lượng chi phí."""

from uuid import uuid4

from core.config import ExtractionConfig
from modules.ai.usage.aggregate import (
    by_operation_from_calls,
    merge_operation_rollups,
    rollup_calls_by_operation,
)
from modules.ai.usage.cost import estimate_cost_usd
from modules.ai.usage.report import gemini_usage_from_extraction_report
from modules.ai.usage.service import GeminiUsageService
from modules.cv.domain.enums import CvProcessingStatus, CvFileType
from modules.cv.infrastructure.persistence.models.tables.cv_file import CvFileModel


def test_gemini_usage_from_extraction_report_adds_cost() -> None:
    report = {
        'stage': 'completed',
        'llm': {
            'model': 'gemini-2.5-flash',
            'calls': [
                {
                    'operation': 'cv_profile',
                    'duration_ms': 100.0,
                    'prompt_tokens': 1_000,
                    'candidates_tokens': 200,
                    'total_tokens': 1_200,
                }
            ],
            'totals': {
                'duration_ms': 100.0,
                'prompt_tokens': 1_000,
                'candidates_tokens': 200,
                'total_tokens': 1_200,
            },
        },
        'timing': {'parse_ms': 50.0},
    }
    config = ExtractionConfig(
        input_token_usd_per_million=1.0,
        output_token_usd_per_million=2.0,
    )
    block = gemini_usage_from_extraction_report(report, config=config)
    assert block is not None
    assert block['totals']['estimated_cost_usd'] == round(1000 / 1e6 + 200 * 2 / 1e6, 6)
    assert block['timing']['parse_ms'] == 50.0


def test_estimate_cost_none_when_rates_zero() -> None:
    assert (
        estimate_cost_usd(
            prompt_tokens=100,
            candidates_tokens=50,
            config=ExtractionConfig(
                input_token_usd_per_million=0,
                output_token_usd_per_million=0,
            ),
        )
        is None
    )


def test_extraction_config_default_token_rates() -> None:
    config = ExtractionConfig()
    assert config.input_token_usd_per_million == 0.30
    assert config.output_token_usd_per_million == 2.50
    cost = estimate_cost_usd(
        prompt_tokens=1_000_000,
        candidates_tokens=0,
        config=config,
    )
    assert cost == 0.30


def test_usage_from_file_maps_calls_and_metadata() -> None:
    file_id = uuid4()
    cv_id = uuid4()
    file = CvFileModel(
        id=file_id,
        cv_id=cv_id,
        file_name='cv.pdf',
        file_path='s3://x/cv.pdf',
        file_type=CvFileType.PDF,
        file_size=1,
        processing_status=CvProcessingStatus.COMPLETED,
        extraction_report={
            'llm': {
                'model': 'gemini-2.5-flash',
                'recorded_at': '2026-01-01T00:00:00+00:00',
                'calls': [
                    {
                        'operation': 'cv_profile',
                        'duration_ms': 10.0,
                        'prompt_tokens': 1,
                        'candidates_tokens': 2,
                        'total_tokens': 3,
                    }
                ],
                'totals': {
                    'duration_ms': 10.0,
                    'prompt_tokens': 1,
                    'candidates_tokens': 2,
                    'total_tokens': 3,
                },
            },
            'timing': {'parse_ms': 5.0},
        },
    )
    service = GeminiUsageService(conn=None)
    dto = service._usage_from_file(file)
    assert dto is not None
    assert dto.cv_file_id == file_id
    assert dto.file_name == 'cv.pdf'
    assert dto.processing_status == 'completed'
    assert len(dto.calls) == 1
    assert dto.calls[0].operation == 'cv_profile'
    assert dto.timing == {'parse_ms': 5.0}
    assert dto.by_operation is not None
    assert dto.by_operation.cv_profile is not None
    assert dto.by_operation.cv_profile.duration_ms == 10.0
    assert dto.by_operation.cv_depth is None


def test_rollup_calls_by_operation_profile_and_depth() -> None:
    config = ExtractionConfig()
    calls = [
        {
            'operation': 'cv_profile',
            'duration_ms': 100.0,
            'prompt_tokens': 10,
            'candidates_tokens': 5,
            'total_tokens': 15,
        },
        {
            'operation': 'cv_depth',
            'duration_ms': 40.0,
            'prompt_tokens': 20,
            'candidates_tokens': 8,
            'total_tokens': 28,
        },
    ]
    view = by_operation_from_calls(calls, config=config)
    assert view['cv_profile']['duration_ms'] == 100.0
    assert view['cv_depth']['duration_ms'] == 40.0
    merged = merge_operation_rollups(
        rollup_calls_by_operation(calls, config=config),
        rollup_calls_by_operation(calls, config=config),
    )
    assert merged['cv_profile']['duration_ms'] == 200.0
    assert merged['cv_depth']['duration_ms'] == 80.0


def test_usage_from_file_by_operation_both_phases() -> None:
    file = CvFileModel(
        id=uuid4(),
        cv_id=uuid4(),
        file_name='cv.pdf',
        file_path='s3://x/cv.pdf',
        file_type=CvFileType.PDF,
        file_size=1,
        processing_status=CvProcessingStatus.COMPLETED,
        extraction_report={
            'llm': {
                'model': 'gemini-2.5-flash',
                'calls': [
                    {
                        'operation': 'cv_profile',
                        'duration_ms': 3.0,
                        'prompt_tokens': 1,
                        'candidates_tokens': 1,
                        'total_tokens': 2,
                    },
                    {
                        'operation': 'cv_depth',
                        'duration_ms': 7.0,
                        'prompt_tokens': 2,
                        'candidates_tokens': 1,
                        'total_tokens': 3,
                    },
                ],
                'totals': {'duration_ms': 10.0},
            },
        },
    )
    dto = GeminiUsageService(conn=None)._usage_from_file(file)
    assert dto is not None
    assert dto.by_operation is not None
    assert dto.by_operation.cv_profile is not None
    assert dto.by_operation.cv_depth is not None
    assert dto.by_operation.cv_profile.duration_ms == 3.0
    assert dto.by_operation.cv_depth.duration_ms == 7.0