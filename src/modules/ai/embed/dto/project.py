"""Input DTO cho EmbeddingType.PROJECT."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ProjectEmbedInputDTO(BaseModel):
    id: str | None = None
    name: str
    role: str | None = None
    description: str | None = None
    responsibilities: str | None = None
    achievements: str | None = None
    duration_months: int | None = None
    domains: list[str] = Field(default_factory=list)
    technical_focus: list[str] = Field(default_factory=list)
    skills_canonical: list[str] = Field(default_factory=list)
    evidence_quote: str | None = None
