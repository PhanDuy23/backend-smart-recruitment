"""Facade cho encoder layer.

Đây là điểm truy cập duy nhất từ bên ngoài encoder/.
Các module khác chỉ gọi hàm embed() ở đây mà không cần biết
model cụ thể nào đang được sử dụng bên trong.

Để đổi model: chỉ cần thay dòng import bên dưới, toàn bộ
code bên ngoài encoder/ không cần thay đổi.
"""

from __future__ import annotations

from modules.ai.embed.dto.embed_result import EmbedResultDTO
from modules.ai.embed.encoder.bge_encoder import bge_embed, bge_embed_batch


def embed(text: str) -> EmbedResultDTO:
    """Encode text thành vector.

    Args:
        text: Đoạn text cần encode.

    Returns:
        EmbedResultDTO chứa vector, tên model và số chiều.
    """
    return bge_embed(text)


def embed_batch(texts: list[str]) -> list[EmbedResultDTO]:
    """Encode nhiều đoạn text trong một lần gọi model."""
    return bge_embed_batch(texts)
