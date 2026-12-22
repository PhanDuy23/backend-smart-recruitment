"""Datetime values in API JSON (ISO 8601, aligned with DB / ORM)."""

from __future__ import annotations

from datetime import UTC, date, datetime

# Windows datetime.fromtimestamp() chỉ hỗ trợ timestamp >= -43200 (1970-01-01 UTC−12).
# Clamp về 0 cho các giá trị âm để tránh OSError trên Windows.
_MIN_TIMESTAMP: float = 0.0


def to_api_datetime(value: float | date | datetime | None) -> datetime | None:
    """Map domain epoch or ORM datetime to API response datetime."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return (
            value.replace(tzinfo=UTC)
            if value.tzinfo is None
            else value.astimezone(UTC)
        )
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=UTC)
    ts = max(value, _MIN_TIMESTAMP)
    return datetime.fromtimestamp(ts, tz=UTC)


def to_domain_timestamp(value: float | date | datetime | None) -> float | None:
    """Map API / DTO datetime (or legacy epoch) to domain entity timestamp."""
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC).timestamp()
        return value.timestamp()
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=UTC).timestamp()
    return value
