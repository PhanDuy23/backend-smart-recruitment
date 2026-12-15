import asyncio
from contextlib import asynccontextmanager, suppress

import uvicorn

import modules.ai.embed.persistence.entity  # noqa: F401
import modules.availability.models  # noqa: F401
import modules.cv.infrastructure.persistence.models
import modules.email_cv.models  # noqa: F401
import modules.recruitment_sessions.models  # noqa: F401
import modules.notifications.models  # noqa: F401
import modules.offers.models  # noqa: F401

# Đăng ký DB models của từng module để init_db() tạo bảng khi khởi động
import modules.users.infrastructure.persistence.models  # noqa: F401
from core.app import create_default_app
from core.config import settings
from modules.ai.extract.di import provider as extract_provider
from modules.ai.presentation.gemini_usage_api import router as gemini_usage_router
from modules.ai.usage.di import provider as gemini_usage_provider
from modules.auth.di import provider as auth_provider
from modules.auth.presentation.api import router as auth_router
from modules.availability.api import router as availability_router
from modules.availability.di import provider as availability_provider
from modules.cv.di import cv_file_provider
from modules.scoring.di import ranking_eval_provider, scoring_provider
from modules.scoring.presentation.api.ranking_eval import router as scoring_ranking_eval_router
from modules.cv.presentation.api import (
    candidate_profile_router,
    cv_list_router,
    cv_profile_router,
    cv_upload_router,
)
from modules.cv.presentation.api.cv_download import router as cv_download_router
from modules.cv.presentation.api.get_cv_detail import router as cv_detail_router
from modules.cv.presentation.api.extraction import router as cv_extraction_router
from modules.cv.presentation.api.extraction_accuracy import (
    router as cv_extraction_accuracy_router,
)
from modules.dashboard.api import router as dashboard_router
from modules.process_intelligence.api import router as resource_allocation_router
from modules.email_cv.api import router as gmail_router
from modules.email_cv.candidate_email_api import router as candidate_email_router
from modules.email_cv.invitation_api import router as invitation_email_router
from modules.email_cv.template_api import router as email_template_router
from modules.email_cv.di import provider as gmail_provider
from modules.recruitment_sessions.di import provider as sessions_provider
from modules.recruitment_sessions.sessions_api import router as sessions_router
from modules.job_description.api.hm_api import router as jd_hm_router
from modules.job_description.api.hr_api import router as jd_hr_router
from modules.job_description.di import provider as jd_provider
from modules.notifications.api import router as notifications_router
from modules.notifications.di import provider as notifications_provider
from modules.offers.di import provider as offers_provider
from modules.offers.offer_api import router as offers_router
from modules.users.di import provider as users_provider
from modules.users.presentation.api import router as users_router

app = create_default_app(
    providers=[
        notifications_provider,
        sessions_provider,
        jd_provider,
        gmail_provider,
        auth_provider,
        availability_provider,
        extract_provider,
        gemini_usage_provider,
        users_provider,
        cv_file_provider,
        scoring_provider,
        ranking_eval_provider,
        offers_provider,
    ],
    routers=[
        notifications_router,
        sessions_router,
        dashboard_router,
        resource_allocation_router,
        jd_hm_router,
        jd_hr_router,
        availability_router,
        gmail_router,
        candidate_email_router,
        invitation_email_router,
        email_template_router,
        auth_router,
        users_router,
        cv_upload_router,
        cv_extraction_router,
        cv_extraction_accuracy_router,
        scoring_ranking_eval_router,
        gemini_usage_router,
        cv_list_router,
        cv_profile_router,
        cv_download_router,
        cv_detail_router,
        candidate_profile_router,
        offers_router,
    ],
)

# Run only inside the serving process lifespan (not the reload supervisor).
original_lifespan = app.router.lifespan_context


@asynccontextmanager
async def application_lifespan(application):
    async with original_lifespan(application):
        task = None
        outbound_task = None
        extraction_task = None
        if settings.extraction.worker_enabled:

            async def run_extraction():
                from modules.cv.application.extraction_worker import CvExtractionWorker

                while True:
                    try:
                        worker = await application.state.dishka_container.get(
                            CvExtractionWorker
                        )
                        await worker.run()
                    except Exception as error:
                        application.state.logger.error(
                            'Cannot start CV extraction worker',
                            error_type=type(error).__name__,
                        )
                        await asyncio.sleep(settings.extraction.worker_interval_seconds)

            extraction_task = asyncio.create_task(
                run_extraction(), name='cv-extraction'
            )
        if settings.gmail.outbound_enabled:

            async def run_outbound():
                from modules.email_cv.candidate_email_worker import CandidateEmailWorker

                while True:
                    try:
                        worker = await application.state.dishka_container.get(
                            CandidateEmailWorker
                        )
                        await worker.run()
                    except Exception as error:
                        application.state.logger.error(
                            'Cannot start candidate email worker',
                            error_type=type(error).__name__,
                        )
                        await asyncio.sleep(settings.gmail.outbound_interval_seconds)

            outbound_task = asyncio.create_task(
                run_outbound(), name='candidate-email-outbox'
            )
        if settings.gmail.auto_sync_enabled:

            async def run_gmail():
                from modules.email_cv.auto_sync import GmailAutoSyncService

                while True:
                    try:
                        worker = await application.state.dishka_container.get(
                            GmailAutoSyncService
                        )
                        await worker.run()
                    except Exception as error:
                        application.state.logger.error(
                            'Cannot start Gmail worker', error_type=type(error).__name__
                        )
                        await asyncio.sleep(settings.gmail.sync_interval_seconds)

            task = asyncio.create_task(run_gmail(), name='gmail-auto-sync')
        try:
            yield
        finally:
            from modules.notifications.realtime import manager

            if extraction_task:
                extraction_task.cancel()
                with suppress(asyncio.CancelledError):
                    await extraction_task
            if outbound_task:
                outbound_task.cancel()
                with suppress(asyncio.CancelledError):
                    await outbound_task
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
            await manager.shutdown()


app.router.lifespan_context = application_lifespan

if __name__ == '__main__':
    uvicorn.run(
        'main:app',
        host='0.0.0.0',
        port=settings.server.port,
        log_config=None,
        reload=settings.server.is_dev,
        forwarded_allow_ips='*' if settings.server.behind_proxy else None,
    )
