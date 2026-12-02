"""Extract structured CV content from text using the shared Gemini client."""

from functools import lru_cache
from pathlib import Path

import httpx
from pydantic import ValidationError

from core.config import ExtractionConfig
from modules.ai.extract.domain.cv_profile import CVProfile
from modules.ai.extract.domain.exceptions import (
    ExtractionConfigError,
    ExtractionInputError,
    ExtractionOutputError,
)
from modules.ai.extract.domain.interfaces import ProfileExtractorABC
from modules.ai.extract.infrastructure.extractors.gemini_client import GeminiClient
from modules.ai.extract.infrastructure.extractors.gemini_schema import (
    GeminiCVSchema,
    response_schema,
)

_PROMPT_FILE = (
    Path(__file__).resolve().parents[2] / 'system-prompt' / 'system prompt cv.md'
)


@lru_cache(maxsize=1)
def _load_system_prompt() -> str:
    """Read the extraction prompt from the repo file once per process."""
    try:
        return _PROMPT_FILE.read_text(encoding='utf-8').strip()
    except FileNotFoundError as error:
        message = f'Extraction system prompt not found: {_PROMPT_FILE}'
        raise ExtractionConfigError(message) from error


class GeminiProfileExtractor(ProfileExtractorABC):
    def __init__(
        self,
        config: ExtractionConfig,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._config = config
        self._client = GeminiClient(config, transport=transport)

    def extract(self, text: str) -> CVProfile:
        if not text.strip() or len(text) > self._config.max_text_chars:
            message = 'CV text is empty or exceeds the extraction text limit.'
            raise ExtractionInputError(message)
        raw = self._client.generate(
            system_prompt=_load_system_prompt(),
            user_text=text,
            response_schema=response_schema(),
        )
        try:
            return GeminiCVSchema.model_validate_json(raw).to_profile()
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            message = 'Gemini returned invalid CV data; the result was not saved.'
            failure = ExtractionOutputError(message)
            # CLI diagnostics exclude raw CV values and provider payloads.
            failure.diagnostics = (
                [
                    {
                        'field': list(item['loc']),
                        'type': item['type'],
                        'message': item['msg'],
                    }
                    for item in error.errors(
                        include_input=False,
                        include_context=False,
                        include_url=False,
                    )
                ]
                if isinstance(error, ValidationError)
                else [{'type': type(error).__name__}]
            )
            raise failure from None
