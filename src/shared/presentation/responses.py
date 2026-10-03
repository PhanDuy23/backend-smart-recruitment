from typing import Any

from fastapi import status
from fastapi.responses import Response
from pydantic import BaseModel, Field


# ── Success responses ──────────────────────────────────────────────────────────

class DataResponse[T](BaseModel):
    """Success response wrapping a single data object."""

    success: bool = Field(True, description='Whether the request was successful')
    data: T = Field(..., description='Response payload')


class MessageResponse(BaseModel):
    """Success response with no data payload (e.g. after delete)."""

    success: bool = Field(True, description='Whether the request was successful')
    message: str = Field(..., description='Human-readable result message')


class PaginationMeta(BaseModel):
    """Pagination metadata included in list responses."""

    total: int = Field(..., description='Total number of items in the collection')
    page: int = Field(..., description='Current page number (1-indexed)')
    page_size: int = Field(..., description='Number of items per page')
    skip: int = Field(..., description='Number of items skipped')


class PaginatedResponse[T](BaseModel):
    """Success response wrapping a paginated list of items."""

    success: bool = Field(True, description='Whether the request was successful')
    data: list[T] = Field(..., description='List of items on the current page')
    pagination: PaginationMeta = Field(..., description='Pagination metadata')


# ── HTTP 204 No Content ────────────────────────────────────────────────────────

class NoContent(Response):
    """HTTP 204 No Content — used for DELETE endpoints."""

    def __init__(self, status_code: int = status.HTTP_204_NO_CONTENT) -> None:
        super().__init__(status_code=status_code)


# ── Helpers ────────────────────────────────────────────────────────────────────

def data_response(data: Any) -> DataResponse:
    """Wrap any data object in a DataResponse."""
    return DataResponse(data=data)


def message_response(message: str) -> MessageResponse:
    """Return a success message response."""
    return MessageResponse(message=message)


def paginated_response(
    data: list[Any],
    total: int,
    page: int,
    page_size: int,
    skip: int,
) -> PaginatedResponse:
    """Build a paginated response."""
    return PaginatedResponse(
        data=data,
        pagination=PaginationMeta(
            total=total,
            page=page,
            page_size=page_size,
            skip=skip,
        ),
    )
