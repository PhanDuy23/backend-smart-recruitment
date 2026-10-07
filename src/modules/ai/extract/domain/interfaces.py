from abc import ABC, abstractmethod
from pathlib import Path

from modules.ai.extract.domain.cv_profile import CVProfile


class TextParserABC(ABC):
    @abstractmethod
    def parse(self, file_path: Path) -> str:
        """Read text from a CV file."""


class ProfileExtractorABC(ABC):
    @abstractmethod
    def extract(self, text: str) -> CVProfile:
        """Extract profile information from text."""
