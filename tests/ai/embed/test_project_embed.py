"""Tests format_project (legacy service thay bằng formatter trong batch)."""

from __future__ import annotations

from modules.ai.embed.dto.project import ProjectEmbedInputDTO
from modules.ai.embed.text.cv import format_project


class TestFormatProject:
    def test_includes_role_and_description(self) -> None:
        text = format_project(
            ProjectEmbedInputDTO(
                name='HR System',
                role='Lead',
                description='Internal HR portal',
            )
        )
        assert text is not None
        assert 'Dự án: HR System' in text
        assert 'Mô tả: Internal HR portal' in text

    def test_blank_name_returns_none(self) -> None:
        assert format_project(ProjectEmbedInputDTO(name='   ')) is None