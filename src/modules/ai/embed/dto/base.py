"""Base DTO cho tất cả embed input — chứa các trường định danh chung."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel


class BaseCvEmbedDTO(BaseModel):
    """Base class cho mọi embed input DTO.

    Mọi DTO embed đều cần biết CV nào và tenant nào để lưu đúng record.
    """

    cv_id: UUID
    tenant_id: UUID
