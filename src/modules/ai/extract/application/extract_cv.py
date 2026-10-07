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
            file_path = command.file_path
            text = self._parser.parse(file_path)
            profile = self._extractor.extract(text)
            profile.fileName = file_path.name
            profile.filePath = str(file_path)
            profile.fileType = file_path.suffix.lower()
            profile.fileSize = file_path.stat().st_size
            profile.extractedText = text
            return Ok(profile)
        except Exception as error:
            return Err(error)
