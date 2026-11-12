from abc import ABC, abstractmethod
from pathlib import Path

from modules.ai.extract.domain.cv_profile import CVProfile
from modules.ai.extract.domain.parsed_cv import ParsedCV


class TextParserABC(ABC):
    def parse_document(self, file_path: Path) -> ParsedCV:
        return ParsedCV(self.parse(file_path))

    @abstractmethod
    def parse(self, file_path: Path) -> str:
        """Read text from a CV file."""


class ProfileExtractorABC(ABC):
    @abstractmethod
    def extract(self, text: str) -> CVProfile:
        """Extract profile information from text."""
