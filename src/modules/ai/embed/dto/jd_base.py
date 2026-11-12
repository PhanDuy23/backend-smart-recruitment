"""Base DTO cho embed input của job description."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel


class BaseJdEmbedDTO(BaseModel):
    jd_id: UUID
