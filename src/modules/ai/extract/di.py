from dishka import Provider, Scope

from core.config import settings
from modules.ai.extract.application.extract_cv import ExtractCVHandler
from modules.ai.extract.application.services.jd_extraction import (
    JdExtractionService,
)
from modules.ai.extract.domain.interfaces import (
    ProfileExtractorABC,
    TextParserABC,
)
from modules.ai.extract.infrastructure.extractors.gemini_extractor import (
    GeminiProfileExtractor,
)
from modules.ai.extract.infrastructure.parsers.file_parser import CVFileParser
from modules.ai.senocr.service import SenOcrService


def get_profile_extractor() -> ProfileExtractorABC:
    return GeminiProfileExtractor(settings.extraction)


def get_ocr_service() -> SenOcrService:
    return SenOcrService(settings.ocr)


def get_text_parser(ocr: SenOcrService) -> TextParserABC:
    return CVFileParser(ocr)


def get_jd_extraction_service() -> JdExtractionService:
    return JdExtractionService(settings.extraction)


provider = Provider(scope=Scope.APP)
provider.provide(get_ocr_service)
provider.provide(get_text_parser, provides=TextParserABC)
provider.provide(get_profile_extractor, provides=ProfileExtractorABC)
provider.provide(ExtractCVHandler)
provider.provide(get_jd_extraction_service, provides=JdExtractionService)
