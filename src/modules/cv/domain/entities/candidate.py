from typing import Self
from uuid import UUID

from pydantic import Field

from modules.cv.domain.enums import Gender
from shared.domain.bases.entity import Entity


class Candidate(Entity):
    tenant_id: UUID
    full_name: str = Field(min_length=1, max_length=255)
    email: str | None = Field(default=None, max_length=255)
    phone_number: str | None = Field(default=None, max_length=50)
    address: str | None = None
    date_of_birth: float | None = None  # Unix timestamp
    gender: Gender | None = None

    linked_in_url: str | None = Field(default=None, max_length=500)
    github_url: str | None = Field(default=None, max_length=500)
    portfolio_url: str | None = Field(default=None, max_length=500)

    created_by: UUID | None = None
    updated_by: UUID | None = None
    deleted_at: float | None = None  # Unix timestamp, None = not deleted

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    class Builder(Entity.Builder):
        def __init__(self) -> None:
            super().__init__()
            self._tenant_id = None
            self._full_name = None
            self._email = None
            self._phone_number = None
            self._address = None
            self._date_of_birth = None
            self._gender = None
            self._linked_in_url = None
            self._github_url = None
            self._portfolio_url = None
            self._created_by = None
            self._updated_by = None
            self._deleted_at = None

        def with_tenant_id(self, tenant_id: UUID) -> Self:
            self._tenant_id = tenant_id
            return self

        def with_full_name(self, full_name: str) -> Self:
            self._full_name = full_name
            return self

        def with_email(self, email: str | None) -> Self:
            self._email = email
            return self

        def with_phone_number(self, phone_number: str | None) -> Self:
            self._phone_number = phone_number
            return self

        def with_address(self, address: str | None) -> Self:
            self._address = address
            return self

        def with_date_of_birth(self, date_of_birth: float | None) -> Self:
            self._date_of_birth = date_of_birth
            return self

        def with_gender(self, gender: Gender | str | None) -> Self:
            self._gender = gender
            return self

        def with_linked_in_url(self, linked_in_url: str | None) -> Self:
            self._linked_in_url = linked_in_url
            return self

        def with_github_url(self, github_url: str | None) -> Self:
            self._github_url = github_url
            return self

        def with_portfolio_url(self, portfolio_url: str | None) -> Self:
            self._portfolio_url = portfolio_url
            return self

        def with_created_by(self, created_by: UUID | None) -> Self:
            self._created_by = created_by
            return self

        def with_updated_by(self, updated_by: UUID | None) -> Self:
            self._updated_by = updated_by
            return self

        def with_deleted_at(self, deleted_at: float | None) -> Self:
            self._deleted_at = deleted_at
            return self

        def build(self) -> 'Candidate':
            return Candidate.model_validate(
                {
                    'id': self._id,
                    'tenant_id': self._tenant_id,
                    'full_name': self._full_name,
                    'email': self._email,
                    'phone_number': self._phone_number,
                    'address': self._address,
                    'date_of_birth': self._date_of_birth,
                    'gender': self._gender,
                    'linked_in_url': self._linked_in_url,
                    'github_url': self._github_url,
                    'portfolio_url': self._portfolio_url,
                    'created_by': self._created_by,
                    'updated_by': self._updated_by,
                    'deleted_at': self._deleted_at,
                }
            )
