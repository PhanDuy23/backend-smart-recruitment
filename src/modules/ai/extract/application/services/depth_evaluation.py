"""DepthEvaluationService — LLM rubric đánh giá chiều sâu kỹ thuật per work/project.

Chạy SAU khi CV detail đã persist; thất bại không làm fail job extraction.
Xem docs/cv-v2/04-extraction-pipeline.md.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from core.config import ExtractionConfig, settings
from core.logger import get_app_logger
from modules.ai.extract.domain.exceptions import (
    ExtractionConfigError,
    ExtractionOutputError,
)
from modules.ai.extract.infrastructure.extractors.gemini_client import GeminiClient
from modules.ai.extract.infrastructure.extractors.gemini_generate_result import (
    GeminiGenerateResult,
)

logger = get_app_logger('cv.depth_evaluation')

_PROMPT_FILE = (
    Path(__file__).resolve().parents[2] / 'system-prompt' / 'system promt depth evaluation.md'
)


@lru_cache(maxsize=1)
def _load_system_prompt() -> str:
    """Read the depth-evaluation prompt from the repo file once per process."""
    try:
        return _PROMPT_FILE.read_text(encoding='utf-8').strip()
    except FileNotFoundError as error:
        message = f'Depth evaluation system prompt not found: {_PROMPT_FILE}'
        raise ExtractionConfigError(message) from error

ENTRY_KIND = Literal['work', 'project']


class DepthEntry(BaseModel):
    kind: ENTRY_KIND
    position_or_role: str | None = None
    company_or_name: str | None = None
    text: str


class DepthEvaluationResult(BaseModel):
    technical_complexity_score: int = Field(ge=1, le=5)
    impact_score: int = Field(ge=1, le=5)
    ownership_level: Literal[
        'Executor', 'Contributor', 'Core Contributor', 'Feature Owner', 'Lead'
    ]
    evidence_quote: str = Field(max_length=500)


class DepthEvaluationResponse(BaseModel):
    evaluations: list[DepthEvaluationResult]


def _response_json_schema() -> dict:
    schema = DepthEvaluationResponse.model_json_schema()
    # Gemini chỉ hỗ trợ một số JSON Schema keys — giữ tối giản như extraction.
    return {
        'type': 'object',
        'properties': {
            'evaluations': {
                'type': 'array',
                'items': {
                    'type': 'object',
                    'properties': {
                        'technical_complexity_score': {
                            'type': 'integer', 'minimum': 1, 'maximum': 5,
                        },
                        'impact_score': {
                            'type': 'integer', 'minimum': 1, 'maximum': 5,
                        },
                        'ownership_level': {
                            'type': 'string',
                            'enum': [
                                'Executor', 'Contributor',
                                'Core Contributor', 'Feature Owner', 'Lead',
                            ],
                        },
                        'evidence_quote': {'type': 'string'},
                    },
                    'required': [
                        'technical_complexity_score', 'impact_score',
                        'ownership_level', 'evidence_quote',
                    ],
                },
            },
        },
        'required': ['evaluations'],
    }


class DepthEvaluationService:
    """Gọi Gemini 1 lần cho toàn bộ entries của một CV."""

    def __init__(self, config: ExtractionConfig | None = None) -> None:
        self._config = config or settings.extraction
        self._client = GeminiClient(self._config)

    def evaluate(
        self, entries: list[DepthEntry]
    ) -> tuple[list[DepthEvaluationResult], GeminiGenerateResult | None]:
        """Trả về (evaluations, gemini usage). Raise khi fail."""
        if not entries:
            return [], None
        generated = self._client.generate(
            system_prompt=_load_system_prompt(),
            user_text=self._build_user_content(entries),
            response_schema=_response_json_schema(),
        )
        try:
            parsed = DepthEvaluationResponse.model_validate_json(generated.text)
            return parsed.evaluations, generated
        except ValidationError:
            raise ExtractionOutputError(
                'Gemini depth evaluation returned invalid data.'
            ) from None

    @staticmethod
    def _build_user_content(entries: list[DepthEntry]) -> str:
        parts = []
        for index, entry in enumerate(entries):
            header = f'[{index}] ({entry.kind})'
            if entry.position_or_role:
                header += f' {entry.position_or_role}'
            if entry.company_or_name:
                header += f' @ {entry.company_or_name}'
            parts.append(f'{header}\n{entry.text}')
        return '\n\n'.join(parts)
