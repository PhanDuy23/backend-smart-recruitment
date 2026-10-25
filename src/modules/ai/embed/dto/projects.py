"""Input DTO cho embedding projects của CV."""

from __future__ import annotations

from modules.ai.embed.dto.base import BaseCvEmbedDTO
from modules.ai.embed.dto.project import ProjectEmbedInputDTO


class ProjectsEmbedInputDTO(BaseCvEmbedDTO):
    projects: list[ProjectEmbedInputDTO]
