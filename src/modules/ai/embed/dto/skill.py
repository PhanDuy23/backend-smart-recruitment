"""Input DTO cho EmbeddingType.SKILLS."""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel


class SkillEmbedInputDTO(BaseModel):
    """Một kỹ năng trong CV.

    Bỏ: skill_type — chỉ là enum phân loại (TECHNICAL/SOFT), không mang
    ngữ nghĩa tìm kiếm.
    """

    name: str
    years_of_experience: Decimal | None = None
    description: str | None = None
