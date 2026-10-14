from __future__ import annotations

from datetime import datetime

from modules.cv.domain.entities.candidate import Candidate
from shared.presentation.datetime_fields import to_api_datetime
from shared.presentation.dtos import EntityResponseDTO


class CandidateDTO(EntityResponseDTO):
    full_name: str
    email: str | None
    phone_number: str | None
    address: str | None
    date_of_birth: datetime | None
    gender: str | None
    linked_in_url: str | None
    github_url: str | None
    portfolio_url: str | None

    @classmethod
    def from_entity(cls, e: Candidate) -> CandidateDTO:
        return cls(
            id=str(e.id),
            full_name=e.full_name,
            email=e.email,
            phone_number=e.phone_number,
            address=e.address,
            date_of_birth=to_api_datetime(e.date_of_birth),
            gender=e.gender.value if e.gender else None,
            linked_in_url=e.linked_in_url,
            github_url=e.github_url,
            portfolio_url=e.portfolio_url,
            created_at=to_api_datetime(e.created_at),
            updated_at=to_api_datetime(e.updated_at),
        )
