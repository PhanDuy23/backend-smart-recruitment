"""Input DTO cho embedding toàn bộ skills của CV."""

from __future__ import annotations

from modules.ai.embed.dto.base import BaseCvEmbedDTO
from modules.ai.embed.dto.skill import SkillEmbedInputDTO


class SkillsEmbedInputDTO(BaseCvEmbedDTO):
    skills: list[SkillEmbedInputDTO]
