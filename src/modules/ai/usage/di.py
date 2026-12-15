from dishka import Provider, Scope

from modules.ai.usage.service import GeminiUsageService

provider = Provider(scope=Scope.APP)
provider.provide(GeminiUsageService)