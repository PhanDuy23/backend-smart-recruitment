"""Input DTO cho EmbeddingType.EDUCATION."""

from __future__ import annotations

from pydantic import BaseModel


class EducationEmbedInputDTO(BaseModel):
    institution: str
    degree: str | None = None
    field_of_study: str | None = None
    description: str | None = None
    is_tech_major: bool = False
    gpa: float | None = None
    gpa_scale: float | None = None
