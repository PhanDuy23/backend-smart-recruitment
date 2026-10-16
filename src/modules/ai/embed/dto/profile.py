"""Input DTO cho EmbeddingType.PROFILE."""

from __future__ import annotations


from pydantic import BaseModel


class ProfileEmbedInputDTO(BaseModel):
    """Thông tin mang ngữ nghĩa của ứng viên.

    Bỏ: email, phone_number, gender, address, linked_in_url, github_url,
    portfolio_url — đây là thông tin định danh/liên hệ, không mang ngữ nghĩa
    tìm kiếm.
    """
    
    total_months_of_experience: int | None = None
    summary: str | None = None
