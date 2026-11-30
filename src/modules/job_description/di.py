"""Dependency Injection cho module job_description."""

from dishka import Provider, Scope

from modules.job_description.services.hm_service import HiringManagerJdService
from modules.job_description.services.hr_service import HrManagerJdService

provider = Provider(scope=Scope.APP)
provider.provide(HiringManagerJdService)
provider.provide(HrManagerJdService)
