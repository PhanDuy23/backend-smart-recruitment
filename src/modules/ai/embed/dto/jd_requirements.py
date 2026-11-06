from __future__ import annotations

from modules.ai.embed.dto.jd_base import BaseJdEmbedDTO


class JdRequirementsEmbedInputDTO(BaseJdEmbedDTO):
    required_experience: str
    min_experience_months: int | None = None
