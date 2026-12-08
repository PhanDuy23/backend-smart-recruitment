"""Kết quả một lần gọi Gemini generateContent (text + usage)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GeminiGenerateResult:
    text: str
    model: str
    duration_ms: float
    prompt_tokens: int | None
    candidates_tokens: int | None
    total_tokens: int | None

    def to_llm_call(self, operation: str) -> dict:
        return {
            'operation': operation,
            'duration_ms': round(self.duration_ms, 1),
            'prompt_tokens': self.prompt_tokens,
            'candidates_tokens': self.candidates_tokens,
            'total_tokens': self.total_tokens,
        }