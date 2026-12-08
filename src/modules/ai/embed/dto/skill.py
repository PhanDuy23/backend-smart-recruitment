"""Input DTO cho EmbeddingType.SKILLS."""

from __future__ import annotations

from pydantic import BaseModel


class SkillEmbedInputDTO(BaseModel):
    name: str
    canonical: str | None = None
    months_of_experience: int | None = None
    description: str | None = None
