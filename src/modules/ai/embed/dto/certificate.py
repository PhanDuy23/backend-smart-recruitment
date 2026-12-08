"""Input DTO cho EmbeddingType.CERTIFICATE."""

from __future__ import annotations

from pydantic import BaseModel


class CertificateEmbedInputDTO(BaseModel):
    name: str
    issuing_organization: str | None = None
    description: str | None = None
    credibility_tier: str | None = None
