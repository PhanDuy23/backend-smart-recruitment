from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from core.config import settings


def mock_s3_storage() -> MagicMock:
    storage = MagicMock()
    storage.config = settings.s3
    storage.configured = MagicMock()
    storage.put = AsyncMock()
    return storage
