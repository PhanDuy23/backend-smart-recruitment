import json
from collections.abc import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from dishka import (
    AsyncContainer,
    Provider,
    Scope,
    make_async_container,
)
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Engine
from sqlalchemy.ext.compiler import compiles

from core.app import create_app, register_middlewares
from modules.users.domain.interfaces.repositories import (
    UserRepositoryABC,
)
from modules.users.infrastructure.persistence.repositories.mock import (
    MockUserRepository,
)
from shared.application.instrumentation import (
    CreationUseCaseInstrumentation,
    DeletionUseCaseInstrumentation,
    ListingUseCaseInstrumentation,
    RetrievalUseCaseInstrumentation,
    UpdateUseCaseInstrumentation,
    UseCaseInstrumentation,
)


@compiles(JSONB, 'sqlite')
def _compile_jsonb_for_sqlite_tests(_type, _compiler, **_kwargs):
    """Allow CV fixtures to create shared metadata after embedding imports."""
    return 'JSON'


@pytest.fixture(autouse=True)
def sqlite_jsonb_compatibility():
    """Shared metadata includes JD's PostgreSQL JSON check in SQLite tests."""

    def jsonb_typeof(value):
        if value is None:
            return None
        parsed = json.loads(value)
        if isinstance(parsed, list):
            return 'array'
        if isinstance(parsed, dict):
            return 'object'
        if parsed is None:
            return 'null'
        if isinstance(parsed, bool):
            return 'boolean'
        if isinstance(parsed, (int, float)):
            return 'number'
        return 'string'

    def register(connection, _record):
        if 'sqlite' in type(connection).__module__:
            connection.create_function('jsonb_typeof', 1, jsonb_typeof)

    event.listen(Engine, 'connect', register)
    try:
        yield
    finally:
        event.remove(Engine, 'connect', register)


@pytest.fixture
def mock_profile_extractor():
    """Deterministic extraction output; never call an external API in unit tests."""
    from unittest.mock import Mock

    from modules.ai.extract.domain.cv_profile import Candidate, CVProfile, Education
    from modules.ai.extract.domain.interfaces import ProfileExtractorABC

    extractor = Mock(spec=ProfileExtractorABC)
    extractor.extract.side_effect = lambda _text: CVProfile(
        candidate=Candidate(
            full_name='Test Candidate',
            email='test@example.com',
            phone_number='0901234567',
        ),
        educations=[
            Education(institution='Test University', description='Test education')
        ],
    )
    return extractor


def get_use_case_instrumentation() -> UseCaseInstrumentation:
    return UseCaseInstrumentation()


provider = Provider(scope=Scope.APP)
provider.provide(MockUserRepository, provides=UserRepositoryABC)
provider.provide(get_use_case_instrumentation, provides=CreationUseCaseInstrumentation)
provider.provide(get_use_case_instrumentation, provides=DeletionUseCaseInstrumentation)
provider.provide(get_use_case_instrumentation, provides=RetrievalUseCaseInstrumentation)
provider.provide(get_use_case_instrumentation, provides=ListingUseCaseInstrumentation)
provider.provide(get_use_case_instrumentation, provides=UpdateUseCaseInstrumentation)


@pytest_asyncio.fixture(scope='session')
async def container() -> AsyncGenerator[AsyncContainer]:
    container = make_async_container(provider)
    yield container
    await container.close()


@pytest.fixture(scope='session')
def client(container: AsyncContainer) -> Generator[TestClient]:
    app = create_app(container)

    register_middlewares(app, include_rate_limit=False)

    with TestClient(app) as client:
        yield client


@pytest_asyncio.fixture(scope='session')
async def users_repo(container: AsyncContainer) -> MockUserRepository:
    return await container.get(UserRepositoryABC)  # type: ignore
