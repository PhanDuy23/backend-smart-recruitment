import asyncio
from pathlib import Path

from pydantic import BaseModel
from simple_result import Err, Ok, Result

from modules.ai.extract.domain.cv_profile import CVProfile
from modules.ai.extract.domain.interfaces import (
    ProfileExtractorABC,
    TextParserABC,
)
from shared.application.interfaces.command_handler import CommandHandler


class ExtractCVCommand(BaseModel):
    file_path: Path


class ExtractCVHandler(CommandHandler[ExtractCVCommand, Result[CVProfile, Exception]]):
    def __init__(self, parser: TextParserABC, extractor: ProfileExtractorABC) -> None:
        self._parser = parser
        self._extractor = extractor

    async def handle(self, command: ExtractCVCommand) -> Result[CVProfile, Exception]:
        try:
            return Ok(await asyncio.to_thread(self._extract_file, command.file_path))
        except Exception as error:
            return Err(error)

    def _extract_file(self, file_path: Path) -> CVProfile:
        """Run synchronous parsing and extraction outside the API event loop."""
        text = self._parser.parse(file_path)
        if not text.strip():
            message = 'CV contains no readable text; OCR may be required.'
            raise ValueError(message)
        profile = self._extractor.extract(text)
        profile.file_name = file_path.name
        profile.file_path = str(file_path)
        profile.file_type = file_path.suffix.lower()
        profile.file_size = file_path.stat().st_size
        profile.extracted_text = text
        return profile
