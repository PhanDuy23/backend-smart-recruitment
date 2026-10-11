"""Input DTO cho embedding summary của CV."""

from __future__ import annotations

from modules.ai.embed.dto.base import BaseCvEmbedDTO


class SummaryEmbedInputDTO(BaseCvEmbedDTO):
    """Input để embed summary CV.

    Kế thừa cv_id và tenant_id từ BaseCvEmbedDTO.
    """

    summary: str
