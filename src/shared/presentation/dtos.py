from abc import ABC
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DTO(BaseModel, ABC):
    pass


class RequestDTO(DTO, ABC):
    model_config = ConfigDict(
        populate_by_name=True,
    )


class ResponseDTO(DTO, ABC):
    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
    )


class EntityResponseDTO(ResponseDTO, ABC):
    id: str = Field(..., description='Unique identifier of the entity')
    created_at: datetime = Field(
        ..., description='Creation time (ISO 8601 in JSON, same semantics as DB)'
    )
    updated_at: datetime = Field(
        ..., description='Last update time (ISO 8601 in JSON, same semantics as DB)'
    )


class DBHealthStatus(BaseModel):
    connected: bool = Field(..., description='Whether the database connection is active')
    message: str = Field(..., description='"ok" if connected, error message otherwise.')


class ServerHealthResponse(BaseModel):
    message: str = Field(..., description='"ok" if healthy, error message otherwise.')
    healthy: bool = Field(..., description='Health status')
    db: DBHealthStatus | None = Field(None, description='Database connection status')
