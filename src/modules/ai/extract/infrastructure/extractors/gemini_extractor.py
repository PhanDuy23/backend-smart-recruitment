"""Extract structured CV content from text using the Gemini REST API."""

from contextlib import suppress
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore
from time import monotonic, sleep

import httpx
from pydantic import ValidationError

from core.config import ExtractionConfig
from modules.ai.extract.domain.cv_profile import CVProfile
from modules.ai.extract.domain.exceptions import (
    ExtractionConfigError,
    ExtractionInputError,
    ExtractionOutputError,
    ExtractionTimeoutError,
    ExtractionUnavailableError,
)
from modules.ai.extract.domain.interfaces import ProfileExtractorABC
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
        self._transport = transport
        self._limit = BoundedSemaphore(config.max_concurrent_requests)

    def extract(self, text: str) -> CVProfile:
        deadline = (
            monotonic() + self._config.total_timeout_seconds
            if self._config.total_timeout_seconds
            else float('inf')
        )
        if not self._config.api_key.get_secret_value().strip():
            message = 'Configure EXTRACTION__API_KEY to extract CVs with Gemini.'
            raise ExtractionConfigError(message)
        if not text.strip() or len(text) > self._config.max_text_chars:
            message = 'CV text is empty or exceeds the extraction text limit.'
            raise ExtractionInputError(message)
        timeouts = [
            value
            for value in (
                self._config.timeout_seconds,
                self._config.total_timeout_seconds,
            )
            if value > 0
        ]
        if not self._limit.acquire(timeout=min(timeouts) if timeouts else -1):
            message = 'CV extraction is busy; please try again later.'
            raise ExtractionUnavailableError(message)
        try:
            with httpx.Client(
                timeout=self._config.timeout_seconds or None,
                transport=self._transport,
            ) as client:
                response = self._request(client, text, deadline)
            return self._parse_response(response)
        finally:
            self._limit.release()

    def _request(  # noqa: C901 - one bounded retry loop for HTTP and transport failures
        self,
        client: httpx.Client,
        text: str,
        deadline: float,
    ) -> httpx.Response:
        url = (
            'https://generativelanguage.googleapis.com/v1beta/models/'
            f'{self._config.model}:generateContent'
        )
        payload = {
            'systemInstruction': {'parts': [{'text': _load_system_prompt()}]},
            'contents': [{'role': 'user', 'parts': [{'text': text}]}],
            'generationConfig': {
                'temperature': 0,
                'maxOutputTokens': self._config.max_output_tokens,
                'responseMimeType': 'application/json',
                'responseJsonSchema': response_schema(),
            },
        }
        for attempt in range(self._config.max_attempts):
            remaining = deadline - monotonic()
            if remaining <= 0:
                message = 'Gemini extraction exceeded its time budget.'
                raise ExtractionTimeoutError(message)
            delay = float(2**attempt)
            try:
                response = client.post(
                    url,
                    headers={'x-goog-api-key': self._config.api_key.get_secret_value()},
                    json=payload,
                    timeout=(
                        min(self._config.timeout_seconds, remaining)
                        if self._config.timeout_seconds
                        else (remaining if self._config.total_timeout_seconds else None)
                    ),
                )
            except httpx.RequestError as error:
                if attempt + 1 == self._config.max_attempts:
                    error_type = (
                        ExtractionTimeoutError
                        if isinstance(error, httpx.TimeoutException)
                        else ExtractionUnavailableError
                    )
                    message = (
                        'Gemini request failed or timed out; please try again later.'
                    )
                    raise error_type(message) from None
            else:
                if response.is_success:
                    if monotonic() > deadline:
                        message = 'Gemini extraction exceeded its time budget.'
                        raise ExtractionTimeoutError(message)
                    return response
                if response.status_code not in {429, 500, 502, 503, 504}:
                    message = (
                        'Gemini configuration/request rejected '
                        f'(HTTP {response.status_code}).'
                    )
                    raise ExtractionConfigError(message)
                if attempt + 1 == self._config.max_attempts:
                    message = (
                        f'Gemini is temporarily unavailable or its quota is exhausted '
                        f'(HTTP {response.status_code}).'
                    )
                    raise ExtractionUnavailableError(message)
                with suppress(ValueError):
                    delay = max(delay, float(response.headers.get('Retry-After', '0')))
            if delay >= deadline - monotonic():
                message = 'Gemini retry cannot complete within its time budget.'
                raise ExtractionTimeoutError(message)
            sleep(delay)
        message = 'Gemini extraction did not complete.'
        raise ExtractionUnavailableError(message)

    @staticmethod
    def _parse_response(response: httpx.Response) -> CVProfile:
        try:
            candidates = response.json().get('candidates', [])
            if not candidates or candidates[0].get('finishReason') != 'STOP':
                message = (
                    'Gemini returned no complete CV result (blocked or truncated).'
                )
                raise ExtractionOutputError(message)
            parts = candidates[0]['content']['parts']
            text = ''.join(
                part.get('text', '') for part in parts if not part.get('thought')
            )
            return GeminiCVSchema.model_validate_json(text).to_profile()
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
