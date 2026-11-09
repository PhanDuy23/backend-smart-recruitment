from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class ScreeningDecision(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    result: Literal['PASSED', 'REJECTED']
    note: str = Field(default='', max_length=2000)


class SendCvPassedEmail(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    idempotency_key: UUID
    recipient: EmailStr = Field(max_length=255)
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=20000)

    @field_validator('subject', 'recipient')
    @classmethod
    def safe_header(cls, value):
        if any(ord(character) < 32 or ord(character) == 127 for character in value):
            raise ValueError('Email headers cannot contain control characters.')
        return value
