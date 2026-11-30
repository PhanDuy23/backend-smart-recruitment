"""Dependency Injection cho recruitment session module."""

from dishka import Provider, Scope

from modules.recruitment_sessions.sessions_service import RecruitmentSessionService

provider = Provider(scope=Scope.APP)
provider.provide(RecruitmentSessionService)
