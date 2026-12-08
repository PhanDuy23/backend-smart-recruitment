"""Gemini generateContent client dùng chung — retry, backoff, error mapping.

Một bản duy nhất của logic HTTP/retry cho CV extraction, JD auto-fill
và depth evaluation. Callers chỉ giữ phần parse schema riêng.
"""

from contextlib import suppress
from threading import BoundedSemaphore
from time import monotonic, sleep

import httpx

from core.config import ExtractionConfig
from core.logger import get_app_logger
from modules.ai.extract.domain.exceptions import (
    ExtractionConfigError,
    ExtractionOutputError,
    ExtractionTimeoutError,
    ExtractionUnavailableError,
)
from modules.ai.extract.infrastructure.extractors.gemini_generate_result import (
    GeminiGenerateResult,
)

logger = get_app_logger('ai.gemini')

_URL = (
    'https://generativelanguage.googleapis.com/v1beta/models/'
    '{model}:generateContent'
)


class GeminiClient:
    """POST generateContent; trả về text của candidate đầu tiên."""

    def __init__(
        self,
        config: ExtractionConfig,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._config = config
        self._transport = transport
        self._limit = BoundedSemaphore(config.max_concurrent_requests)

    def generate(
        self,
        *,
        system_prompt: str,
        user_text: str,
        response_schema: dict,
    ) -> GeminiGenerateResult:
        """Trả về text + usage của response STOP, hoặc raise."""
        deadline = (
            monotonic() + self._config.total_timeout_seconds
            if self._config.total_timeout_seconds
            else float('inf')
        )
        if not self._config.api_key.get_secret_value().strip():
            message = 'Configure EXTRACTION__API_KEY to use the Gemini extractor.'
            raise ExtractionConfigError(message)
        timeouts = [
            value
            for value in (
                self._config.timeout_seconds,
                self._config.total_timeout_seconds,
            )
            if value > 0
        ]
        if not self._limit.acquire(timeout=min(timeouts) if timeouts else -1):
            message = 'Gemini extraction is busy; please try again later.'
            raise ExtractionUnavailableError(message)
        try:
            t0 = monotonic()
            with httpx.Client(
                timeout=self._config.timeout_seconds or None,
                transport=self._transport,
            ) as client:
                response = self._request(
                    client, system_prompt, user_text, response_schema, deadline
                )
            elapsed_ms = (monotonic() - t0) * 1000
            text = self._text_from_response(response)
            usage = response.json().get('usageMetadata', {})
            logger.info(
                'Gemini request completed',
                model=self._config.model,
                duration_ms=round(elapsed_ms, 1),
                prompt_tokens=usage.get('promptTokenCount'),
                candidates_tokens=usage.get('candidatesTokenCount'),
                total_tokens=usage.get('totalTokenCount'),
                output_chars=len(text),
            )
            return GeminiGenerateResult(
                text=text,
                model=self._config.model,
                duration_ms=elapsed_ms,
                prompt_tokens=usage.get('promptTokenCount'),
                candidates_tokens=usage.get('candidatesTokenCount'),
                total_tokens=usage.get('totalTokenCount'),
            )
        finally:
            self._limit.release()

    def _request(  # noqa: C901 - one bounded retry loop for HTTP and transport failures
        self,
        client: httpx.Client,
        system_prompt: str,
        user_text: str,
        response_schema: dict,
        deadline: float,
    ) -> httpx.Response:
        url = _URL.format(model=self._config.model)
        payload = {
            'systemInstruction': {'parts': [{'text': system_prompt}]},
            'contents': [{'role': 'user', 'parts': [{'text': user_text}]}],
            'generationConfig': {
                'temperature': 0,
                'maxOutputTokens': self._config.max_output_tokens,
                'responseMimeType': 'application/json',
                'responseJsonSchema': response_schema,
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
    def _text_from_response(response: httpx.Response) -> str:
        try:
            candidates = response.json().get('candidates', [])
            if not candidates or candidates[0].get('finishReason') != 'STOP':
                message = (
                    'Gemini returned no complete result (blocked or truncated).'
                )
                raise ExtractionOutputError(message)
            parts = candidates[0]['content']['parts']
            return ''.join(
                part.get('text', '') for part in parts if not part.get('thought')
            )
        except ExtractionOutputError:
            raise
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            message = 'Gemini returned an unreadable response envelope.'
            raise ExtractionOutputError(message) from error
