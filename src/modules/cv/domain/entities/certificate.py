from typing import Self
from uuid import UUID

from pydantic import Field

from shared.domain.bases.entity import Entity


class Certificate(Entity):
    cv_id: UUID

    name: str | None = Field(default=None, min_length=1, max_length=255)
    issuing_organization: str | None = Field(default=None, max_length=255)
    issue_date: float | None = None  # Unix timestamp (date precision)
    expiration_date: float | None = None  # Unix timestamp (date precision)
    credential_id: str | None = Field(default=None, max_length=255)
    credential_url: str | None = Field(default=None, max_length=500)
    description: str | None = None

    # ── cv_structured v2 fields (Python-computed) ─────────────────────────────
    credibility_tier: str | None = None  # 'industry_recognized'|'course_completion'|'other'

    created_by: UUID | None = None
    updated_by: UUID | None = None

    class Builder(Entity.Builder):
        def __init__(self) -> None:
            super().__init__()

            self._cv_id = None
            self._name = None
            self._issuing_organization = None
            self._issue_date = None
            self._expiration_date = None
            self._credential_id = None
            self._credential_url = None
            self._description = None
            self._credibility_tier = None
            self._created_by = None
            self._updated_by = None

        def with_cv_id(self, cv_id: UUID) -> Self:
            self._cv_id = cv_id
            return self

        def with_name(self, name: str | None) -> Self:
            self._name = name
            return self

        def with_issuing_organization(self, issuing_organization: str | None) -> Self:
            self._issuing_organization = issuing_organization
            return self

        def with_issue_date(self, issue_date: float | None) -> Self:
            self._issue_date = issue_date
            return self

        def with_expiration_date(self, expiration_date: float | None) -> Self:
            self._expiration_date = expiration_date
            return self

        def with_credential_id(self, credential_id: str | None) -> Self:
            self._credential_id = credential_id
            return self

        def with_credential_url(self, credential_url: str | None) -> Self:
            self._credential_url = credential_url
            return self

        def with_description(self, description: str | None) -> Self:
            self._description = description
            return self

        def with_credibility_tier(self, credibility_tier: str | None) -> Self:
            self._credibility_tier = credibility_tier
            return self

        def with_created_by(self, created_by: UUID | None) -> Self:
            self._created_by = created_by
            return self

        def with_updated_by(self, updated_by: UUID | None) -> Self:
            self._updated_by = updated_by
            return self

        def build(self) -> 'Certificate':
            return Certificate.model_validate(
                {
                    'id': self._id,
                    'cv_id': self._cv_id,
                    'name': self._name,
                    'issuing_organization': self._issuing_organization,
                    'issue_date': self._issue_date,
                    'expiration_date': self._expiration_date,
                    'credential_id': self._credential_id,
                    'credential_url': self._credential_url,
                    'description': self._description,
                    'credibility_tier': self._credibility_tier,
                    'created_by': self._created_by,
                    'updated_by': self._updated_by,
                }
            )
