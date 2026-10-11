"""Input DTO cho EmbeddingType.EXPERIENCE."""

from __future__ import annotations

from pydantic import BaseModel


class WorkExperienceEmbedInputDTO(BaseModel):
    """Một vị trí làm việc trong CV.

    Bỏ: start_date, end_date, is_current, location, employment_type —
    là metadata thời gian/địa điểm, không mang ngữ nghĩa nội dung công việc.
    """

    company_name: str
    position: str
    description: str | None = None
    responsibilities: str | None = None
    achievements: str | None = None
