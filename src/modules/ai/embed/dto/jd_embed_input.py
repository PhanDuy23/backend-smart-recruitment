"""Root aggregator — input đầy đủ để embed một job description."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class JdEmbedInputDTO(BaseModel):
    jd_id: UUID
    role: str | None = None
    level: str | None = None
    description: str | None = None
    domains: list[str] = Field(default_factory=list)
    technical_focus: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    must_have_skills: list[dict[str, Any]] = Field(default_factory=list)
    nice_to_have_skills: list[dict[str, Any]] = Field(default_factory=list)
    required_experience: str | None = None
    min_experience_months: int | None = None
    max_experience_months: int | None = None
    education: dict[str, Any] = Field(default_factory=dict)
    languages: list[dict[str, Any]] = Field(default_factory=list)
    certifications: dict[str, Any] = Field(default_factory=dict)
