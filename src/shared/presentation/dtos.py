from abc import ABC

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class DTO(BaseModel, ABC):
    pass


class RequestDTO(DTO, ABC):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )


class ResponseDTO(DTO, ABC):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class EntityResponseDTO(ResponseDTO, ABC):
    id: str = Field(..., description='Unique identifier of the entity')
    created_at: float = Field(
        ..., description='Unix timestamp of when the entity was created'
    )
    updated_at: float = Field(
        ..., description='Unix timestamp of when the entity was last updated'
    )


class DBHealthStatus(BaseModel):
    connected: bool = Field(..., description='Whether the database connection is active')
    message: str = Field(..., description='"ok" if connected, error message otherwise.')


class ServerHealthResponse(BaseModel):
    message: str = Field(..., description='"ok" if healthy, error message otherwise.')
    healthy: bool = Field(..., description='Health status')
    db: DBHealthStatus | None = Field(None, description='Database connection status')
