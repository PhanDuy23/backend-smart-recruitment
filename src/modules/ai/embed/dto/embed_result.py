"""Output DTO cho kết quả embedding từ encoder."""

from __future__ import annotations

from pydantic import BaseModel


class EmbedResultDTO(BaseModel):
    """Kết quả encode một đoạn text thành vector.

    Attributes:
        vector:    Vector embedding dạng list[float].
        model:     Tên model đã dùng để encode, ví dụ 'BAAI/bge-m3'.
        dim:       Số chiều của vector.
    """

    vector: list[float]
    model: str
    dim: int
