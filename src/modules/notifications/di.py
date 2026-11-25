from dishka import Provider, Scope

from modules.notifications.publisher import NotificationPublisher
from modules.notifications.service import NotificationService
from shared.application.interfaces.notification_publisher import (
    NotificationPublisherABC,
)

provider = Provider(scope=Scope.APP)
provider.provide(NotificationService)
provider.provide(NotificationPublisher, provides=NotificationPublisherABC)
