from dishka import Provider, Scope
from modules.jobs.service import JdService
from modules.jobs.hr_manager_service import HrManagerJdService
from modules.jobs.sessions_service import RecruitmentSessionService

provider = Provider(scope=Scope.APP)
provider.provide(JdService)
provider.provide(HrManagerJdService)
provider.provide(RecruitmentSessionService)
