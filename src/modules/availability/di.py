from dishka import Provider, Scope

from modules.availability.service import AvailabilityScheduleService

provider = Provider(scope=Scope.APP)
provider.provide(AvailabilityScheduleService)