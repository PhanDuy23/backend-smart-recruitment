from modules.cv.presentation.api.get_cv_list import router as cv_list_router
from modules.cv.presentation.api.profile_update import (
    candidate_router as candidate_profile_router,
    cv_profile_router,
)
from modules.cv.presentation.api.upload import router as cv_upload_router

__all__ = [
    'candidate_profile_router',
    'cv_list_router',
    'cv_profile_router',
    'cv_upload_router',
]
