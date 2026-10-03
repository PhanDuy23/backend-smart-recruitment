import uvicorn

from core.app import create_default_app
from core.config import settings
from modules.users.di import provider as users_provider
from modules.users.infrastructure.persistence.admin import UserAdmin
from modules.users.presentation.api import router as users_router

# Register each module's DB models for auto table creation
import modules.users.infrastructure.persistence.models  # noqa: F401

app = create_default_app(
    providers=[users_provider],
    routers=[users_router],
    admin_views=[UserAdmin],
)

if __name__ == '__main__':
    uvicorn.run(
        'main:app',
        host='0.0.0.0',
        port=settings.server.port,
        log_config=None,
        reload=settings.server.is_dev,
        forwarded_allow_ips='*' if settings.server.behind_proxy else None,
    )
