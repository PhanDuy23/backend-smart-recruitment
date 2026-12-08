"""Input DTO cho EmbeddingType.PROFILE."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ProvenSkillEmbedInputDTO(BaseModel):
    canonical: str
    total_months_used: int | None = None


class ProfileLanguageEmbedInputDTO(BaseModel):
    name: str
    certificate: str | None = None


class ProfileEmbedInputDTO(BaseModel):
    """Hồ sơ tổng quan — không gồm PII / URL ứng viên."""

    title: str | None = None
    level: str | None = None
    total_months_of_experience: int | None = None
    summary: str | None = None
    domains: list[str] = Field(default_factory=list)
    technical_focus: list[str] = Field(default_factory=list)
    proven_skills: list[ProvenSkillEmbedInputDTO] = Field(default_factory=list)
    languages: list[ProfileLanguageEmbedInputDTO] = Field(default_factory=list)
