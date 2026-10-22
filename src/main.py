import uvicorn

import modules.cv.infrastructure.persistence.models

# Đăng ký DB models của từng module để init_db() tạo bảng khi khởi động
import modules.users.infrastructure.persistence.models  # noqa: F401
from core.app import create_default_app
from core.config import settings
from modules.ai.extract.di import provider as extract_provider
from modules.auth.di import provider as auth_provider
from modules.auth.presentation.api import router as auth_router
from modules.cv.di import cv_file_provider
from modules.cv.presentation.api import cv_list_router, cv_upload_router
from modules.users.di import provider as users_provider
from modules.users.presentation.api import router as users_router

app = create_default_app(
    providers=[
        auth_provider,
        extract_provider,
        users_provider,
        cv_file_provider,
    ],
    routers=[
        auth_router,
        users_router,
        cv_upload_router,
        cv_list_router,
    ],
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
