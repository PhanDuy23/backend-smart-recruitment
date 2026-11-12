"""Tests cho encoder layer của ai/embed module.

Coverage:
  - bge_encoder.bge_embed(): mock model qua _model singleton, kiểm tra EmbedResultDTO
  - bge_encoder: lazy-load — BGEM3FlagModel không được import ở module level
  - encoder/main.embed(): facade delegates đúng sang bge_embed
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from modules.ai.embed.dto.embed_result import EmbedResultDTO


def _make_mock_model(dim: int = 1024) -> MagicMock:
    """Tạo mock model trả về list float giả (không cần numpy)."""
    mock_model = MagicMock()
    fake_vector = [float(i % 10) / 10 for i in range(dim)]
    mock_model.encode.return_value = {'dense_vecs': [fake_vector]}
    return mock_model


# ── bge_encoder ────────────────────────────────────────────────────────────────

class TestBgeEncoder:
    def setup_method(self) -> None:
        """Inject mock model trực tiếp vào singleton trước mỗi test."""
        import modules.ai.embed.encoder.bge_encoder as enc
        self._enc = enc
        self._mock_model = _make_mock_model()
        enc._model = self._mock_model

    def teardown_method(self) -> None:
        """Reset singleton sau mỗi test."""
        self._enc._model = None

    def test_returns_embed_result_dto(self) -> None:
        from modules.ai.embed.encoder.bge_encoder import bge_embed
        result = bge_embed('Python developer 5 years')
        assert isinstance(result, EmbedResultDTO)

    def test_vector_length_is_1024(self) -> None:
        from modules.ai.embed.encoder.bge_encoder import bge_embed
        result = bge_embed('test text')
        assert result.dim == 1024
        assert len(result.vector) == 1024

    def test_model_name_is_bge_m3(self) -> None:
        from modules.ai.embed.encoder.bge_encoder import bge_embed
        result = bge_embed('test')
        assert result.model == 'BAAI/bge-m3'

    def test_vector_is_list_of_float(self) -> None:
        from modules.ai.embed.encoder.bge_encoder import bge_embed
        result = bge_embed('test')
        assert isinstance(result.vector, list)
        assert all(isinstance(v, float) for v in result.vector)

    def test_encode_called_with_correct_args(self) -> None:
        from modules.ai.embed.encoder.bge_encoder import bge_embed
        bge_embed('hello world')
        self._mock_model.encode.assert_called_once_with(
            ['hello world'], batch_size=1, max_length=512
        )

    def test_batch_encode_returns_one_result_per_text(self) -> None:
        from modules.ai.embed.encoder.bge_encoder import bge_embed_batch

        v1 = [float(i % 10) / 10 for i in range(1024)]
        v2 = [float((i + 1) % 10) / 10 for i in range(1024)]
        self._mock_model.encode.return_value = {'dense_vecs': [v1, v2]}

        results = bge_embed_batch(['first', 'second'])
        assert len(results) == 2
        assert len(results[0].vector) == 1024
        assert len(results[1].vector) == 1024
        self._mock_model.encode.assert_called_once_with(
            ['first', 'second'], batch_size=2, max_length=512
        )

    def test_lazy_load_not_imported_at_module_level(self) -> None:
        """FlagEmbedding không được import ở module level — chỉ lazy inside _get_model."""
        import modules.ai.embed.encoder.bge_encoder as enc
        assert not hasattr(enc, 'BGEM3FlagModel')

    def test_lazy_load_reuses_singleton(self) -> None:
        """_get_model() trả về cùng instance khi _model đã set."""
        from modules.ai.embed.encoder.bge_encoder import _get_model
        m1 = _get_model()
        m2 = _get_model()
        assert m1 is m2


# ── encoder/main (facade) ──────────────────────────────────────────────────────

class TestEncoderFacade:
    def test_embed_delegates_to_bge(self) -> None:
        """encoder/main.embed() phải gọi đúng sang bge_embed."""
        fake_result = EmbedResultDTO(vector=[0.1] * 1024, model='BAAI/bge-m3', dim=1024)

        with patch('modules.ai.embed.encoder.main.bge_embed', return_value=fake_result) as mock_bge:
            from modules.ai.embed.encoder.main import embed
            result = embed('some cv text')

        mock_bge.assert_called_once_with('some cv text')
        assert result == fake_result

    def test_embed_returns_embed_result_dto(self) -> None:
        fake_result = EmbedResultDTO(vector=[0.0] * 1024, model='BAAI/bge-m3', dim=1024)

        with patch('modules.ai.embed.encoder.main.bge_embed', return_value=fake_result):
            from modules.ai.embed.encoder.main import embed
            result = embed('text')

        assert isinstance(result, EmbedResultDTO)
