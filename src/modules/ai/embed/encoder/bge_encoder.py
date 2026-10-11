"""BGE-M3 encoder — encode text thành vector 1024 chiều.

Model: BAAI/bge-m3
  - Đa ngôn ngữ, hỗ trợ tiếng Việt và tiếng Anh
  - Output: 1024 chiều
  - Normalize cosine similarity
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from FlagEmbedding import BGEM3FlagModel as BGEM3FlagModelType

from modules.ai.embed.dto.embed_result import EmbedResultDTO

_MODEL_NAME = 'BAAI/bge-m3'
_DIM = 1024
_model: BGEM3FlagModelType | None = None


def _get_model() -> BGEM3FlagModelType:
    """Lazy-load model — chỉ tải một lần khi gọi lần đầu."""
    global _model
    if _model is None:
        from FlagEmbedding import BGEM3FlagModel
        _model = BGEM3FlagModel(_MODEL_NAME, use_fp16=True)
    return _model


def bge_embed(text: str) -> EmbedResultDTO:
    """Encode text thành vector.

    Args:
        text: Đoạn text cần encode.

    Returns:
        EmbedResultDTO chứa vector, tên model và số chiều.
    """
    model = _get_model()
    output = model.encode(text, batch_size=1, max_length=512)
    raw = output['dense_vecs'][0]
    vector: list[float] = raw.tolist() if hasattr(raw, 'tolist') else list(raw)
    return EmbedResultDTO(vector=vector, model=_MODEL_NAME, dim=_DIM)
