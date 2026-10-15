from dishka import Provider, Scope

from core.config import settings
from modules.ai.extract.application.extract_cv import ExtractCVHandler
from modules.ai.extract.domain.interfaces import (
    ProfileExtractorABC,
    TextParserABC,
)
from modules.ai.extract.infrastructure.extractors.gemini_extractor import (
    GeminiProfileExtractor,
)
from modules.ai.extract.infrastructure.parsers.file_parser import CVFileParser


def get_profile_extractor() -> ProfileExtractorABC:
    return GeminiProfileExtractor(settings.extraction)


provider = Provider(scope=Scope.APP)
provider.provide(CVFileParser, provides=TextParserABC)
provider.provide(get_profile_extractor, provides=ProfileExtractorABC)
provider.provide(ExtractCVHandler)
