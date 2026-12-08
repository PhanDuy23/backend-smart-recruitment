"""Metadata for JD–CV embedding match (list/filter)."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from shared.presentation.dtos import ResponseDTO


class JdCvMatchPairKey(StrEnum):
    DESCRIPTION_PROFILE = 'description_profile'
    SKILLS_SKILLS = 'skills_skills'
    REQUIREMENTS_EXPERIENCE = 'requirements_experience'
    REQUIREMENTS_PROJECT = 'requirements_project'


PAIR_ORDER: tuple[JdCvMatchPairKey, ...] = (
    JdCvMatchPairKey.DESCRIPTION_PROFILE,
    JdCvMatchPairKey.SKILLS_SKILLS,
    JdCvMatchPairKey.REQUIREMENTS_EXPERIENCE,
    JdCvMatchPairKey.REQUIREMENTS_PROJECT,
)


class JdCvMatchPairDTO(ResponseDTO):
    pair: JdCvMatchPairKey
    similarity: float | None = None
    included_in_aggregate: bool = False
    jd_content: str | None = None
    cv_content: str | None = None
    cv_chunk_index: int | None = None
    cv_source_id: str | None = None


class JdCvMatchDTO(ResponseDTO):
    """Cosine similarity aggregate between JD vectors (session's JD) and CV vectors."""

    jd_id: str
    recruitment_session_id: str
    aggregate: Literal['mean', 'sum']
    pair_count: int
    score: float | None
    pairs: list[JdCvMatchPairDTO]