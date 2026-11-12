from pathlib import Path
from unittest.mock import Mock

import pytest
from dishka import make_async_container

from modules.ai.extract.application.extract_cv import ExtractCVCommand, ExtractCVHandler
from modules.ai.extract.di import provider
from modules.ai.extract.domain.interfaces import ProfileExtractorABC, TextParserABC
from modules.ai.extract.domain.parsed_cv import ParsedCV


@pytest.fixture(autouse=True)
def use_mock_extractor(monkeypatch, mock_profile_extractor):
    monkeypatch.setattr(
        'modules.ai.extract.di.GeminiProfileExtractor',
        lambda _config: mock_profile_extractor,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize('filename', ['Sample CV.docx', 'Sample CV_pdf.pdf'])
async def test_extract_sample_file(filename: str) -> None:
    file_path = Path(__file__).parent / 'fixtures' / 'cv' / filename
    container = make_async_container(provider)
    try:
        handler = await container.get(ExtractCVHandler)
        result = await handler.handle(ExtractCVCommand(file_path=file_path))
        assert result, str(result.unwrap_error()) if not result else ''
        profile = result.unwrap_value()
        assert profile.extracted_text
        assert profile.extracted_text.strip()
        assert profile.file_name == filename
        assert profile.file_size == file_path.stat().st_size
        # Extraction can be partial; missing names must not discard usable data.
        assert profile.candidate.phone_number
    finally:
        await container.close()


@pytest.mark.asyncio
async def test_empty_text_does_not_extract_profile(tmp_path: Path) -> None:
    parser = Mock(spec=TextParserABC)
    parser.parse_document.return_value = ParsedCV(' \n ')
    extractor = Mock(spec=ProfileExtractorABC)
    handler = ExtractCVHandler(parser, extractor)
    result = await handler.handle(ExtractCVCommand(file_path=tmp_path / 'scan.pdf'))
    assert not result
    assert 'no readable text' in str(result.unwrap_error())
    extractor.extract.assert_not_called()


@pytest.mark.asyncio
async def test_missing_file_returns_error(tmp_path: Path) -> None:
    container = make_async_container(provider)
    try:
        handler = await container.get(ExtractCVHandler)
        result = await handler.handle(
            ExtractCVCommand(file_path=tmp_path / 'missing.docx')
        )
        assert not result
    finally:
        await container.close()
