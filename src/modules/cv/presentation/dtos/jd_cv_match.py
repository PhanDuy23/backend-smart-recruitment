"""Metadata for JD–CV embedding match (list/filter)."""

from __future__ import annotations

from shared.presentation.dtos import ResponseDTO


class JdCvMatchDTO(ResponseDTO):
    """Cosine similarity aggregate between JD vectors (session's JD) and CV vectors."""

    jd_id: str
    recruitment_session_id: str
    aggregate: str  # mean | sum
    pair_count: int
    score: float | None
