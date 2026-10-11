from __future__ import annotations

from modules.cv.domain.entities.certificate import Certificate
from shared.presentation.dtos import EntityResponseDTO


class CertificateDTO(EntityResponseDTO):
    name: str | None
    issuing_organization: str | None
    issue_date: float | None
    expiration_date: float | None
    credential_id: str | None
    credential_url: str | None
    description: str | None

    @classmethod
    def from_entity(cls, e: Certificate) -> CertificateDTO:
        return cls(
            id=str(e.id),
            name=e.name,
            issuing_organization=e.issuing_organization,
            issue_date=e.issue_date,
            expiration_date=e.expiration_date,
            credential_id=e.credential_id,
            credential_url=e.credential_url,
            description=e.description,
            created_at=e.created_at,
            updated_at=e.updated_at,
        )
