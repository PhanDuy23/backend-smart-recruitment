"""Input DTO cho EmbeddingType.EDUCATION."""

from __future__ import annotations

from pydantic import BaseModel


class EducationEmbedInputDTO(BaseModel):
    """Một mục học vấn trong CV.

    Bỏ: start_date, end_date, gpa — là số liệu/thời gian, không mang
    ngữ nghĩa tìm kiếm ngữ nghĩa.
    """

    institution: str
    degree: str | None = None
    field_of_study: str | None = None
    description: str | None = None
