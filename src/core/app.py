from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from asgi_correlation_id import CorrelationIdMiddleware
from dishka import AsyncContainer, Provider, make_async_container
from dishka.integrations.fastapi import FastapiProvider, setup_dishka
from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.httpsredirect import HTTPSRedirectMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from sqlactive import DBConnection
from sqladmin import Admin, ModelView

from core.config import settings
from core.exception_handlers import exception_handlers
from core.logger import get_app_logger, get_logger, setup_app_logger
from core.middlewares.access_log_middleware import AccessLogMiddleware
from core.middlewares.rate_limit_middleware import RateLimitMiddleware
from core.middlewares.security_headers_middleware import SecurityHeadersMiddleware
from shared.di import DBConnectionProvider
from shared.presentation.api import router as shared_router


def register_middlewares(app: FastAPI, include_rate_limit: bool = True) -> None:
    app.add_middleware(
        SecurityHeadersMiddleware,
        hsts=settings.server.https,
        exclude_from_csp=['docs', 'redoc'],
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors.allow_origins.split(','),
        allow_methods=settings.cors.allow_methods.split(','),
        allow_headers=settings.cors.allow_headers.split(','),
        expose_headers=settings.cors.expose_headers.split(','),
    )
    app.add_middleware(
        AccessLogMiddleware,
        logger=get_logger('access'),
        excluded_path_prefixes=settings.log.access_log_excluded_path_prefixes,
    )
    app.add_middleware(CorrelationIdMiddleware)

    if settings.server.https:
        app.add_middleware(HTTPSRedirectMiddleware)

    if include_rate_limit:
        app.add_middleware(
            RateLimitMiddleware,
            storage_uri=settings.rate_limit.storage_uri.get_secret_value(),
            root_limit=settings.rate_limit.root_limit,
        )

    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.server.allowed_hosts.split(','),
    )


async def _register_admin(
    app: FastAPI,
    container: AsyncContainer,
    admin_views: list[type[ModelView]],
) -> None:
    conn = await container.get(DBConnection)
    admin = Admin(app, session_maker=conn.async_sessionmaker)
    for view in admin_views:
        admin.add_view(view)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.logger.info('Starting app')

    container: AsyncContainer | None = app.state.dishka_container

    if app.state.admin_views and container is not None:
        await _register_admin(app, container, app.state.admin_views)

    app.state.logger.info(settings.startup_msg)

    yield

    app.state.logger.info('Stopping app')

    if container is not None:
        await container.close()

    app.state.logger.info('App stopped')


def create_app(
    container: AsyncContainer,
    routers: list[APIRouter] | None = None,
    admin_views: list[type[ModelView]] | None = None,
    logs_filepath: str | None = None,
) -> FastAPI:
    """Create a FastAPI app with the given container, routers, and admin views.

    Args:
        container:    Dishka DI container with all providers registered.
        routers:      Module API routers to include (shared router always included).
        admin_views:  SQLAdmin ModelView subclasses to register in the admin panel.
        logs_filepath: Path to write logs. None = stdout only.
    """
    app = FastAPI(
        debug=settings.server.debug,
        exception_handlers=exception_handlers,
        lifespan=lifespan,
    )

    setup_app_logger(app=app, filepath=logs_filepath)

    # Always include shared router (health check, etc.)
    app.include_router(shared_router, prefix='/api/v1')

    for router in routers or []:
        app.include_router(router, prefix='/api/v1')

    setup_dishka(container, app)

    app.state.admin_views = admin_views or []

    return app


def create_default_app(
    providers: list[Provider] | None = None,
    routers: list[APIRouter] | None = None,
    admin_views: list[type[ModelView]] | None = None,
) -> FastAPI:
    """Bootstrap the full application.

    Call this from main.py, passing module-specific providers, routers, and admin views.

    Example in main.py:
        from modules.users.di import provider as users_provider
        from modules.users.presentation.api import router as users_router
        from modules.users.infrastructure.persistence.admin import UserAdmin

        app = create_default_app(
            providers=[users_provider],
            routers=[users_router],
            admin_views=[UserAdmin],
        )
    """
    container = make_async_container(
        *(providers or []),
        DBConnectionProvider(
            logger=get_app_logger('db'),
            database_url=settings.database.url,
        ),
        FastapiProvider(),
    )

    app = create_app(
        container=container,
        routers=routers,
        admin_views=admin_views,
        logs_filepath=settings.log.path if not settings.server.is_dev else None,
    )

    register_middlewares(app)

    return app
