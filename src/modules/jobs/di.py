from dishka import Provider, Scope
from modules.jobs.service import JdService

provider = Provider(scope=Scope.APP)
provider.provide(JdService)

from modules.jobs.hr_manager_service import HrManagerJdService

provider.provide(HrManagerJdService)
