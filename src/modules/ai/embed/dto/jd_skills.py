from __future__ import annotations

from modules.ai.embed.dto.jd_base import BaseJdEmbedDTO


class JdSkillsEmbedInputDTO(BaseJdEmbedDTO):
    skills: list[str]
