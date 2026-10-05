import uvicorn

from core.app import create_default_app
from core.config import settings
from modules.cv.cv_profile.di import (
    candidate_provider,
    cv_file_provider,
    cv_level_provider,
    cv_provider,
)
from modules.cv.cv_profile.infrastructure.persistence.admin import (
    CandidateAdmin,
    CvAdmin,
    CvFileAdmin,
    CvLevelAdmin,
)
from modules.cv.cv_profile.presentation.api import (
    candidate_router,
    cv_level_router,
    cv_router,
)
from modules.users.di import provider as users_provider
from modules.users.infrastructure.persistence.admin import UserAdmin
from modules.users.presentation.api import router as users_router

# Đăng ký DB models của từng module để init_db() tạo bảng khi khởi động
import modules.users.infrastructure.persistence.models  # noqa: F401
import modules.cv.cv_profile.infrastructure.persistence.models  # noqa: F401

app = create_default_app(
    providers=[
        users_provider,
        candidate_provider,
        cv_level_provider,
        cv_provider,
        cv_file_provider,
    ],
    routers=[
        users_router,
        candidate_router,
        cv_level_router,
        cv_router,
    ],
    admin_views=[
        UserAdmin,
        CandidateAdmin,
        CvLevelAdmin,
        CvAdmin,
        CvFileAdmin,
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
