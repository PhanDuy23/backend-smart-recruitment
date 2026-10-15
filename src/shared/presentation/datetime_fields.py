"""Datetime values in API JSON (ISO 8601, aligned with DB / ORM)."""

from __future__ import annotations

from datetime import UTC, datetime


def to_api_datetime(value: float | datetime | None) -> datetime | None:
    """Map domain epoch or ORM datetime to API response datetime."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromtimestamp(value, tz=UTC)


def to_domain_timestamp(value: float | datetime | None) -> float | None:
    """Map API / DTO datetime (or legacy epoch) to domain entity timestamp."""
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC).timestamp()
        return value.timestamp()
    return value
