"""Facade cho encoder layer.

Đây là điểm truy cập duy nhất từ bên ngoài encoder/.
Các module khác chỉ gọi hàm embed() ở đây mà không cần biết
model cụ thể nào đang được sử dụng bên trong.

Để đổi model: chỉ cần thay dòng import bên dưới, toàn bộ
code bên ngoài encoder/ không cần thay đổi.
"""

from __future__ import annotations

import threading

from modules.ai.embed.dto.embed_result import EmbedResultDTO
from modules.ai.embed.encoder.bge_encoder import bge_embed

_encoder_lock = threading.Lock()


def embed(text: str) -> EmbedResultDTO:
    """Encode text thành vector.

    Args:
        text: Đoạn text cần encode.

    Returns:
        EmbedResultDTO chứa vector, tên model và số chiều.
    """
    # Lazy model construction and inference share one model per process.
    with _encoder_lock:
        return bge_embed(text)
