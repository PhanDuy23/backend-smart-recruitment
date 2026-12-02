from __future__ import annotations

from datetime import datetime

from modules.cv.domain.entities.certificate import Certificate
from shared.presentation.datetime_fields import to_api_datetime
from shared.presentation.dtos import EntityResponseDTO


class CertificateDTO(EntityResponseDTO):
    name: str | None
    issuing_organization: str | None
    issue_date: datetime | None
    expiration_date: datetime | None
    credential_id: str | None
    credential_url: str | None
    description: str | None

    # ── cv_structured v2 ──────────────────────────────────────────────────────
    credibility_tier: str | None = None

    @classmethod
    def from_entity(cls, e: Certificate) -> CertificateDTO:
        return cls(
            id=str(e.id),
            name=e.name,
            issuing_organization=e.issuing_organization,
            issue_date=to_api_datetime(e.issue_date),
            expiration_date=to_api_datetime(e.expiration_date),
            credential_id=e.credential_id,
            credential_url=e.credential_url,
            description=e.description,
            credibility_tier=e.credibility_tier,
            created_at=to_api_datetime(e.created_at),
            updated_at=to_api_datetime(e.updated_at),
        )
