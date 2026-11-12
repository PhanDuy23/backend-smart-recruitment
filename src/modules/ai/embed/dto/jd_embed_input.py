"""Root aggregator — input đầy đủ để embed một job description."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field


class JdEmbedInputDTO(BaseModel):
    jd_id: UUID
    skills: list[str] = Field(default_factory=list)
    description: str | None = None
    required_experience: str | None = None
    min_experience_months: int | None = None
