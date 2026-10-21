from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from modules.users.domain.enums import Role


class UserListQuery(BaseModel):
    model_config = ConfigDict(extra='forbid')

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    search: str | None = Field(default=None, max_length=255)
    role: Role | None = None
    is_active: bool | None = None
    sort_by: Literal['created_at', 'updated_at', 'username', 'fullname', 'email'] = (
        'created_at'
    )
    sort_order: Literal['asc', 'desc'] = 'desc'

    @field_validator('search')
    @classmethod
    def normalize_search(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None
