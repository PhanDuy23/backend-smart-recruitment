"""PATCH /candidates/{id} and PATCH /cvs/{id} — partial profile updates."""

from __future__ import annotations

import uuid
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from dishka import Provider, Scope, make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.testclient import TestClient

from core.app import create_app, register_middlewares
from modules.auth.presentation.dependencies import require_session_viewer
from modules.cv.application.services.cv_detail_loader import RepositoryCvDetailLoader
from modules.cv.application.use_cases.partial_update_candidate import (
    PartialUpdateCandidateHandler,
)
from modules.cv.application.use_cases.partial_update_cv import PartialUpdateCvHandler
from modules.cv.application.use_cases.upsert_cv_detail import UpsertCvDetailHandler
from modules.cv.domain.entities.candidate import Candidate
from modules.cv.domain.entities.cv import Cv
from modules.cv.domain.entities.project import Project
from modules.cv.domain.enums import CvProcessingStatus, CvStatus
from modules.cv.domain.interfaces.candidate_repository import CandidateRepositoryABC
from modules.cv.domain.interfaces.certificate_repository import CertificateRepositoryABC
from modules.cv.domain.interfaces.cv_file_repository import CvFileRepositoryABC
from modules.cv.domain.interfaces.cv_language_repository import CvLanguageRepositoryABC
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
from modules.cv.domain.interfaces.cv_skill_repository import CvSkillRepositoryABC
from modules.cv.domain.interfaces.education_repository import EducationRepositoryABC
from modules.cv.domain.interfaces.language_repository import LanguageRepositoryABC
from modules.cv.domain.interfaces.project_repository import ProjectRepositoryABC
from modules.cv.domain.interfaces.skill_repository import SkillRepositoryABC
from modules.cv.domain.interfaces.work_experience_repository import (
    WorkExperienceRepositoryABC,
)
from modules.cv.infrastructure.persistence.repositories.mock import (
    MockCandidateRepository,
    MockCertificateRepository,
    MockCvFileRepository,
    MockCvLanguageRepository,
    MockCvRepository,
    MockCvSkillRepository,
    MockEducationRepository,
    MockLanguageRepository,
    MockProjectRepository,
    MockSkillRepository,
    MockWorkExperienceRepository,
)
from modules.cv.presentation.api.profile_update import (
    candidate_router,
    cv_profile_router,
    require_cv_editor,
)
from modules.cv.presentation.dtos.partial_update import (
    PartialUpdateCandidateRequestDTO,
    PartialUpdateCvRequestDTO,
)
from modules.cv.presentation.endpoints import CANDIDATE_PREFIX, CV_PREFIX
from modules.users.domain.enums import Role


@pytest.fixture(autouse=True)
def _patch_cv_embed_after_patch(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _noop(*_args, **_kwargs) -> None:
        return None

    monkeypatch.setattr(
        'modules.ai.embed.schedule_embed._run_embedding_cv',
        _noop,
    )


@pytest.fixture
def candidate_repo() -> MockCandidateRepository:
    return MockCandidateRepository()


@pytest.fixture
def cv_repo() -> MockCvRepository:
    return MockCvRepository()


@pytest.fixture
def child_repos() -> dict:
    return _child_repos()


@pytest.fixture
def proj_repo(child_repos: dict) -> MockProjectRepository:
    return child_repos['proj']


def _child_repos() -> dict:
    return {
        'we': MockWorkExperienceRepository(),
        'edu': MockEducationRepository(),
        'proj': MockProjectRepository(),
        'cert': MockCertificateRepository(),
        'skill': MockSkillRepository(),
        'cv_skill': MockCvSkillRepository(),
        'lang': MockLanguageRepository(),
        'cv_lang': MockCvLanguageRepository(),
        'file': MockCvFileRepository(),
    }


def _build_upsert_handler(
    candidate_repo: MockCandidateRepository,
    cv_repo: MockCvRepository,
    children: dict,
) -> UpsertCvDetailHandler:
    return UpsertCvDetailHandler(
        candidate_repo,
        cv_repo,
        children['we'],
        children['edu'],
        children['proj'],
        children['cert'],
        children['skill'],
        children['cv_skill'],
        children['lang'],
        children['cv_lang'],
    )


def _build_loader(
    candidate_repo: MockCandidateRepository,
    cv_repo: MockCvRepository,
    children: dict,
) -> RepositoryCvDetailLoader:
    return RepositoryCvDetailLoader(
        cv_repo,
        candidate_repo,
        children['file'],
        children['we'],
        children['edu'],
        children['proj'],
        children['cert'],
        children['cv_skill'],
        children['skill'],
        children['cv_lang'],
        children['lang'],
    )


@pytest.fixture
def candidate_handler(candidate_repo: MockCandidateRepository) -> PartialUpdateCandidateHandler:
    return PartialUpdateCandidateHandler(candidate_repo)


class _AsyncContextManagerMock:
    def __init__(self, value=None):
        self.value = value

    async def __aenter__(self):
        return self.value

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return None


def _make_db_conn_mock() -> SimpleNamespace:
    session_mock = MagicMock()
    session_mock.execute = AsyncMock(return_value=MagicMock())
    session_mock.begin = lambda: _AsyncContextManagerMock(session_mock)
    return SimpleNamespace(
        async_sessionmaker=lambda: _AsyncContextManagerMock(session_mock),
    )


@pytest.fixture
def db_conn_mock() -> SimpleNamespace:
    return _make_db_conn_mock()


@pytest.fixture
def cv_handler(
    candidate_repo: MockCandidateRepository,
    cv_repo: MockCvRepository,
    child_repos: dict,
    db_conn_mock: MagicMock,
) -> PartialUpdateCvHandler:
    loader = _build_loader(candidate_repo, cv_repo, child_repos)
    upsert = _build_upsert_handler(candidate_repo, cv_repo, child_repos)
    return PartialUpdateCvHandler(
        loader,
        upsert,
        PartialUpdateCandidateHandler(candidate_repo),
        db_conn_mock,
    )


async def _seed_candidate(repo: MockCandidateRepository) -> Candidate:
    entity = (
        Candidate.Builder()
        .with_full_name('Nguyen Van A')
        .with_email('a@example.com')
        .with_phone_number('0901000001')
        .with_github_url('https://github.com/a')
        .build()
    )
    return await repo.create(entity)


async def _seed_cv(
    repo: MockCvRepository,
    candidate_id: uuid.UUID,
    *,
    title: str = 'Backend Engineer',
    summary: str | None = 'Five years Python',
) -> Cv:
    entity = (
        Cv.Builder()
        .with_candidate_id(candidate_id)
        .with_recruitment_session_id(uuid.uuid4())
        .with_title(title)
        .with_summary(summary)
        .with_expected_salary(Decimal('20000000'))
        .with_currency('VND')
        .build()
    )
    return await repo.create(entity)


async def _seed_project(proj_repo: MockProjectRepository, cv_id: uuid.UUID) -> Project:
    entity = (
        Project.Builder()
        .with_cv_id(cv_id)
        .with_name('Old project')
        .with_description('Initial')
        .build()
    )
    return await proj_repo.create(entity)


@pytest.mark.asyncio
async def test_candidate_patch_only_changes_sent_fields(
    candidate_repo: MockCandidateRepository,
    candidate_handler: PartialUpdateCandidateHandler,
) -> None:
    seeded = await _seed_candidate(candidate_repo)
    dto = PartialUpdateCandidateRequestDTO(full_name='Tran Thi B')
    result = await candidate_handler.handle(seeded.id, uuid.uuid4(), dto)
    assert result
    updated = result.unwrap_value()
    assert updated.full_name == 'Tran Thi B'
    assert updated.email == 'a@example.com'


@pytest.mark.asyncio
async def test_cv_patch_replaces_projects_section(
    candidate_repo: MockCandidateRepository,
    cv_repo: MockCvRepository,
    proj_repo: MockProjectRepository,
    cv_handler: PartialUpdateCvHandler,
) -> None:
    candidate = await _seed_candidate(candidate_repo)
    cv = await _seed_cv(cv_repo, candidate.id)
    old = await _seed_project(proj_repo, cv.id)

    dto = PartialUpdateCvRequestDTO(
        projects=[
            {
                'name': 'Recruitment platform',
                'description': 'ATS backend',
                'role': 'Developer',
            }
        ]
    )
    result = await cv_handler.handle(cv.id, uuid.uuid4(), dto)
    assert result
    detail = result.unwrap_value()
    assert len(detail.projects) == 1
    assert detail.projects[0].name == 'Recruitment platform'
    assert detail.projects[0].id != str(old.id)


@pytest.mark.asyncio
async def test_cv_nested_candidate_patch(
    candidate_repo: MockCandidateRepository,
    cv_repo: MockCvRepository,
    proj_repo: MockProjectRepository,
    cv_handler: PartialUpdateCvHandler,
) -> None:
    candidate = await _seed_candidate(candidate_repo)
    cv = await _seed_cv(cv_repo, candidate.id)
    dto = PartialUpdateCvRequestDTO(
        candidate={'address': 'Da Nang', 'github_url': None}
    )
    result = await cv_handler.handle(cv.id, uuid.uuid4(), dto)
    assert result
    body = result.unwrap_value().candidate
    assert body.address == 'Da Nang'
    assert body.github_url is None


@pytest.fixture
def api_client(
    candidate_repo: MockCandidateRepository,
    cv_repo: MockCvRepository,
    child_repos: dict,
    db_conn_mock: MagicMock,
) -> TestClient:
    loader = _build_loader(candidate_repo, cv_repo, child_repos)
    upsert = _build_upsert_handler(candidate_repo, cv_repo, child_repos)
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: candidate_repo, provides=CandidateRepositoryABC)
    provider.provide(lambda: cv_repo, provides=CvRepositoryABC)
    provider.provide(lambda: loader, provides=RepositoryCvDetailLoader)
    provider.provide(
        lambda: PartialUpdateCandidateHandler(candidate_repo),
        provides=PartialUpdateCandidateHandler,
    )
    provider.provide(
        lambda: PartialUpdateCvHandler(
            loader,
            upsert,
            PartialUpdateCandidateHandler(candidate_repo),
            db_conn_mock,
        ),
        provides=PartialUpdateCvHandler,
    )
    container = make_async_container(provider, FastapiProvider())
    app = create_app(
        container=container,
        routers=[candidate_router, cv_profile_router],
    )
    register_middlewares(app, include_rate_limit=False)
    app.dependency_overrides[require_session_viewer] = lambda: SimpleNamespace(
        id=uuid.uuid4(),
        role=Role.HR,
    )
    app.dependency_overrides[require_cv_editor] = app.dependency_overrides[require_session_viewer]
    return TestClient(app)


@pytest.mark.asyncio
async def test_api_patch_cv_full_detail_response(
    candidate_repo: MockCandidateRepository,
    cv_repo: MockCvRepository,
    api_client: TestClient,
) -> None:
    candidate = await _seed_candidate(candidate_repo)
    cv = await _seed_cv(cv_repo, candidate.id)
    response = api_client.patch(
        f'/api/v1{CV_PREFIX}/{cv.id}',
        json={
            'title': 'Senior Backend',
            'skills': [
                {'name': 'Python', 'skill_type': 'TECHNICAL', 'months_of_experience': 36}
            ],
        },
    )
    assert response.status_code == 200
    data = response.json()['data']
    assert data['title'] == 'Senior Backend'
    assert len(data['skills']) == 1
    assert data['skills'][0]['name'] == 'Python'
    assert 'candidate' in data
    assert 'projects' in data


@pytest.mark.asyncio
async def test_api_patch_empty_body_422(api_client: TestClient) -> None:
    response = api_client.patch(
        f'/api/v1{CANDIDATE_PREFIX}/{uuid.uuid4()}',
        json={},
    )
    assert response.status_code == 422
