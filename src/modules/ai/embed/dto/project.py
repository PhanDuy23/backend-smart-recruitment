"""Input DTO cho EmbeddingType.PROJECT."""

from __future__ import annotations

from pydantic import BaseModel


class ProjectEmbedInputDTO(BaseModel):
    """Một dự án trong CV."""

    name: str
    role: str | None = None
    description: str | None = None
    responsibilities: str | None = None
    achievements: str | None = None
