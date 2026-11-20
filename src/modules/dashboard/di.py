from dishka import Provider, Scope

from modules.dashboard.insights import DashboardInsights
from modules.dashboard.service import HrManagerDashboardService

provider = Provider(scope=Scope.APP)
provider.provide(HrManagerDashboardService)
provider.provide(DashboardInsights)
