from dishka import Provider, Scope

from modules.ai.extract.application.extract_cv import ExtractCVHandler
from modules.ai.extract.domain.interfaces import (
    ProfileExtractorABC,
    TextParserABC,
)
from modules.ai.extract.infrastructure.extractors.profile_extractor import (
    RuleBasedProfileExtractor,
)
from modules.ai.extract.infrastructure.parsers.file_parser import CVFileParser

provider = Provider(scope=Scope.APP)
provider.provide(CVFileParser, provides=TextParserABC)
provider.provide(RuleBasedProfileExtractor, provides=ProfileExtractorABC)
provider.provide(ExtractCVHandler)
