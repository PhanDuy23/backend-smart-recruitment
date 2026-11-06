"""Application-level errors for the CV module."""

from __future__ import annotations


class JdCvSimilaritySortError(Exception):
    """Invalid or unsupported request when sorting by JD–CV embedding similarity."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code
