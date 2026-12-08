"""Input DTO cho EmbeddingType.EXPERIENCE."""

from __future__ import annotations

from pydantic import BaseModel, Field


class WorkExperienceEmbedInputDTO(BaseModel):
    id: str | None = None
    company_name: str | None = None
    position: str | None = None
    employment_type: str | None = None
    description: str | None = None
    responsibilities: str | None = None
    achievements: str | None = None
    duration_months: int | None = None
    domains: list[str] = Field(default_factory=list)
    technical_focus: list[str] = Field(default_factory=list)
    skills_canonical: list[str] = Field(default_factory=list)
    evidence_quote: str | None = None
