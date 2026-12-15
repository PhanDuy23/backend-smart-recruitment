from __future__ import annotations

import uuid
from decimal import Decimal
from types import SimpleNamespace

import pytest
from dishka import Provider, Scope, make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.testclient import TestClient

from core.app import create_app, register_middlewares
from modules.auth.presentation.dependencies import require_interview_participant
from modules.cv.application.services.cv_detail_loader import RepositoryCvDetailLoader
from modules.cv.application.use_cases.get_cv_detail import GetCvDetailHandler
from modules.cv.domain.entities.candidate import Candidate
from modules.cv.domain.entities.cv import Cv
from modules.cv.domain.interfaces.candidate_repository import CandidateRepositoryABC
from modules.cv.domain.interfaces.cv_repository import CvRepositoryABC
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
from modules.cv.presentation.api.get_cv_detail import router as cv_detail_router
from modules.cv.presentation.endpoints import CV_PREFIX
from modules.users.domain.enums import Role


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
def candidate_repo() -> MockCandidateRepository:
    return MockCandidateRepository()


@pytest.fixture
def cv_repo() -> MockCvRepository:
    return MockCvRepository()


@pytest.fixture
def child_repos() -> dict:
    return _child_repos()


async def _seed(candidate_repo: MockCandidateRepository, cv_repo: MockCvRepository) -> Cv:
    candidate = (
        Candidate.Builder()
        .with_full_name('Nguyen Van A')
        .with_email('a@example.com')
        .build()
    )
    await candidate_repo.create(candidate)
    cv = (
        Cv.Builder()
        .with_candidate_id(candidate.id)
        .with_recruitment_session_id(uuid.uuid4())
        .with_title('Backend')
        .with_summary('Python')
        .build()
    )
    return await cv_repo.create(cv)


@pytest.mark.asyncio
async def test_get_cv_detail_handler(
    candidate_repo: MockCandidateRepository,
    cv_repo: MockCvRepository,
    child_repos: dict,
) -> None:
    cv = await _seed(candidate_repo, cv_repo)
    loader = _build_loader(candidate_repo, cv_repo, child_repos)
    handler = GetCvDetailHandler(cv_repo, loader)
    result = await handler.handle(cv.id)
    assert result
    detail = result.unwrap_value()
    assert detail.id == str(cv.id)
    assert detail.title == 'Backend'
    assert detail.candidate.full_name == 'Nguyen Van A'


@pytest.fixture
def client(
    candidate_repo: MockCandidateRepository,
    cv_repo: MockCvRepository,
    child_repos: dict,
) -> TestClient:
    loader = _build_loader(candidate_repo, cv_repo, child_repos)
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: candidate_repo, provides=CandidateRepositoryABC)
    provider.provide(lambda: cv_repo, provides=CvRepositoryABC)
    provider.provide(lambda: loader, provides=RepositoryCvDetailLoader)
    provider.provide(
        lambda: GetCvDetailHandler(cv_repo, loader),
        provides=GetCvDetailHandler,
    )
    container = make_async_container(provider, FastapiProvider())
    app = create_app(container=container, routers=[cv_detail_router])
    register_middlewares(app, include_rate_limit=False)
    app.dependency_overrides[require_interview_participant] = lambda: SimpleNamespace(
        id=uuid.uuid4(),
        role=Role.HR,
    )
    return TestClient(app)


@pytest.mark.asyncio
async def test_api_get_cv_detail(
    candidate_repo: MockCandidateRepository,
    cv_repo: MockCvRepository,
    client: TestClient,
) -> None:
    cv = await _seed(candidate_repo, cv_repo)
    response = client.get(f'/api/v1{CV_PREFIX}/{cv.id}')
    assert response.status_code == 200
    body = response.json()['data']
    assert body['id'] == str(cv.id)
    assert body['title'] == 'Backend'
    assert body['candidate']['full_name'] == 'Nguyen Van A'


@pytest.mark.asyncio
async def test_get_cv_detail_includes_scoring_breakdown(
    candidate_repo: MockCandidateRepository,
    cv_repo: MockCvRepository,
    child_repos: dict,
) -> None:
    cv = await _seed(candidate_repo, cv_repo)
    breakdown = {
        'final_score': 72.45,
        'component_scores': {'tech_skills': 85.2},
    }
    await cv_repo.update(
        cv.model_copy(
            update={
                'final_score': Decimal('72.45'),
                'score': breakdown,
            }
        )
    )
    loader = _build_loader(candidate_repo, cv_repo, child_repos)
    detail = (await GetCvDetailHandler(cv_repo, loader).handle(cv.id)).unwrap_value()
    assert detail.final_score == 72.45
    assert detail.score == breakdown


@pytest.mark.asyncio
async def test_api_get_cv_detail_includes_scoring(
    candidate_repo: MockCandidateRepository,
    cv_repo: MockCvRepository,
    client: TestClient,
) -> None:
    cv = await _seed(candidate_repo, cv_repo)
    breakdown = {'final_score': 61.0, 'reasons': {'tech': 'ok'}}
    await cv_repo.update(
        cv.model_copy(
            update={
                'final_score': Decimal('61.00'),
                'score': breakdown,
            }
        )
    )
    body = client.get(f'/api/v1{CV_PREFIX}/{cv.id}').json()['data']
    assert body['final_score'] == 61.0
    assert body['score'] == breakdown