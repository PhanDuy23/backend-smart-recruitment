from datetime import UTC, datetime
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator


class NotificationResponse(BaseModel):
    id: UUID
    actor_id: UUID | None
    event_type: str
    title: str
    message: str
    resource_type: str
    resource_id: UUID
    metadata: dict
    created_at: datetime
    read_at: datetime | None


class ReadAllRequest(BaseModel):
    model_config = ConfigDict(extra='ignore')
    before: AwareDatetime = Field(
        description='Mark notifications created at or before this UTC-aware timestamp.'
    )

    @field_validator('before')
    @classmethod
    def not_future(cls, value: datetime) -> datetime:
        if value > datetime.now(UTC):
            message = 'before must not be in the future'
            raise ValueError(message)
        return value


class NotificationPage(BaseModel):
    items: list[NotificationResponse]
    total: int
    page: int
    page_size: int
    generated_at: datetime
