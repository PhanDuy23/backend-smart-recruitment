"""Input DTO cho EmbeddingType.SKILLS."""

from __future__ import annotations


from pydantic import BaseModel


class SkillEmbedInputDTO(BaseModel):
    """Một kỹ năng trong CV.

    Bỏ: skill_type — chỉ là enum phân loại (TECHNICAL/SOFT), không mang
    ngữ nghĩa tìm kiếm.
    """

    name: str
    months_of_experience: int | None = None
    description: str | None = None
