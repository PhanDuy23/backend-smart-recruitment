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


def _dense_rows_to_results(dense_vecs: object) -> list[EmbedResultDTO]:
    import numpy as np

    dense = np.asarray(dense_vecs, dtype=np.float32)
    if dense.ndim == 1:
        dense = dense.reshape(1, -1)
    return [
        EmbedResultDTO(vector=dense[i].tolist(), model=_MODEL_NAME, dim=_DIM)
        for i in range(dense.shape[0])
    ]


def bge_embed_batch(texts: list[str]) -> list[EmbedResultDTO]:
    """Encode nhiều đoạn text trong một lần forward."""
    if not texts:
        return []

    model = _get_model()
    batch_size = min(len(texts), 32)
    output = model.encode(texts, batch_size=batch_size, max_length=512)
    return _dense_rows_to_results(output['dense_vecs'])


def bge_embed(text: str) -> EmbedResultDTO:
    """Encode text thành vector."""
    return bge_embed_batch([text])[0]
