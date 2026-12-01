from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

EmailStatus = Literal[
    'DRAFT', 'QUEUED', 'SENDING', 'SENT', 'FAILED', 'UNKNOWN', 'CANCELLED'
]


class DraftContent(BaseModel):
    model_config = ConfigDict(extra='ignore', str_strip_whitespace=True)
    recipient: EmailStr | None = Field(default=None, max_length=255)
    subject: str = Field(default='', max_length=200)
    body: str = Field(default='', max_length=20000)

    @field_validator('recipient', 'subject')
    @classmethod
    def safe_header(cls, value: str | None) -> str | None:
        if value and any(ord(char) < 32 or ord(char) == 127 for char in value):  # noqa: PLR2004
            message = 'Tiêu đề/người nhận không được chứa ký tự điều khiển.'
            raise ValueError(message)
        return value


class CreateEmailDraft(DraftContent):
    idempotency_key: UUID


class UpdateEmailDraft(DraftContent):
    expected_revision: int = Field(ge=1)


class EmailRevision(BaseModel):
    model_config = ConfigDict(extra='ignore')
    expected_revision: int = Field(ge=1)
