"""Tests format_skills (legacy service module dùng formatter mới qua cv_embed_batch)."""

from __future__ import annotations

from modules.ai.embed.dto.skill import SkillEmbedInputDTO
from modules.ai.embed.text.cv import format_skills


class TestFormatSkillsLegacyPrefix:
    def test_ky_nang_prefix(self) -> None:
        text = format_skills(
            [
                SkillEmbedInputDTO(name='Python', months_of_experience=24),
                SkillEmbedInputDTO(name='FastAPI'),
            ],
            set(),
        )
        assert text is not None
        assert text.startswith('Kỹ năng:')
        assert 'Python' in text
        assert 'FastAPI' in text

    def test_empty_returns_none(self) -> None:
        assert format_skills([], set()) is None