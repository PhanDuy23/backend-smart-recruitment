import asyncio
from pathlib import Path

from pydantic import BaseModel
from simple_result import Err, Ok, Result

from modules.ai.extract.domain.cv_profile import CVProfile
from modules.ai.extract.domain.interfaces import (
    ProfileExtractorABC,
    TextParserABC,
)
from modules.ai.extract.domain.parsed_cv import OcrReviewRequired, ParsedCV
from shared.application.interfaces.command_handler import CommandHandler


class ExtractCVCommand(BaseModel):
    file_path: Path


class ExtractCVHandler(CommandHandler[ExtractCVCommand, Result[CVProfile, Exception]]):
    def __init__(self, parser: TextParserABC, extractor: ProfileExtractorABC) -> None:
        self._parser = parser
        self._extractor = extractor

    async def handle(self, command: ExtractCVCommand) -> Result[CVProfile, Exception]:
        parsed = await self.parse(command.file_path)
        if not parsed:
            return Err(parsed.unwrap_error())
        extracted = await self.extract_text(parsed.unwrap_value())
        if not extracted:
            return extracted
        try:
            profile = extracted.unwrap_value()
            profile.file_name = command.file_path.name
            profile.file_path = str(command.file_path)
            profile.file_type = command.file_path.suffix.lower()
            profile.file_size = command.file_path.stat().st_size
            return Ok(profile)
        except Exception as error:
            return Err(error)

    async def parse(self, file_path: Path) -> Result[str, Exception]:
        """Expose parsing separately so upload can persist text before extraction."""
        try:
            parsed = await self.parse_document(file_path)
            if not parsed:
                return Err(parsed.unwrap_error())
            document = parsed.unwrap_value()
            if document.needs_review:
                return Err(OcrReviewRequired(document))
            return Ok(document.text)
        except Exception as error:
            return Err(error)

    async def parse_document(self, file_path: Path) -> Result[ParsedCV, Exception]:
        try:
            document = await asyncio.to_thread(self._parser.parse_document, file_path)
            if not document.text.strip() and not document.needs_review:
                message = 'CV contains no readable text; OCR may be required.'
                return Err(ValueError(message))
            return Ok(document)
        except Exception as error:
            return Err(error)

    async def extract_text(self, text: str) -> Result[CVProfile, Exception]:
        try:
            profile = await asyncio.to_thread(self._extractor.extract, text)
            profile.extracted_text = text
            return Ok(profile)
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
