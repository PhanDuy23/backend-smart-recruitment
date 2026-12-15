from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class RankingEvalLabelItem(BaseModel):
    cv_id: UUID
    relevance: float = Field(ge=0, le=3)


class RankingEvalLabelsRequest(BaseModel):
    recruitment_session_id: UUID
    labels: list[RankingEvalLabelItem] = Field(min_length=1)


class RankingEvalFixtureRequest(BaseModel):
    """Same shape as tests/fixtures/scoring/*.json (single case or {cases: [...]})."""

    model_config = {'extra': 'allow'}

    cases: list[dict[str, Any]] | None = None
    jd: dict[str, Any] | None = None
    cvs: list[dict[str, Any]] | None = None