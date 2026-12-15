"""HTTP API tests cho scoring fields — giả lập call API không cần DB thật.

Pattern:
  - Mock RepositoryCvDetailLoader/GetCvDetailHandler trả CvDetailDTO có final_score + score
  - Mock ListCvsHandler trả CvListSummaryDTO có final_score
  - Dùng TestClient (FastAPI) + Dishka provider giả
  - Không cần DB, không cần extraction
"""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
import pytest_asyncio
from dishka import Provider, Scope, make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.testclient import TestClient
from simple_result import Ok

from core.app import create_app, register_middlewares
from modules.auth.presentation.dependencies import require_interview_participant
from modules.cv.application.services.cv_detail_loader import RepositoryCvDetailLoader
from modules.cv.application.use_cases.get_cv_detail import GetCvDetailHandler
from modules.cv.application.use_cases.list_cvs import ListCvsCommand, ListCvsHandler, ListCvsResult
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
from modules.cv.presentation.api.get_cv_list import router as cv_list_router
from modules.cv.presentation.dtos.candidate import CandidateDTO
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO
from modules.cv.presentation.dtos.cv_list_summary import (
    CvListCountsDTO,
    CvListSummaryDTO,
)
from modules.cv.presentation.endpoints import CV_PREFIX
from modules.users.domain.enums import Role


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

CV_ID = uuid.uuid4()
SESSION_ID = uuid.uuid4()

_MOCK_USER = SimpleNamespace(id=uuid.uuid4(), role=Role.HR)

_SCORE_BREAKDOWN = {
    'cv_id': str(CV_ID),
    'jd_id': str(uuid.uuid4()),
    'final_score': 72.45,
    'weighted_sum': 79.30,
    'disqualified': False,
    'disqualification_reasons': [],
    'has_unevaluated_items': False,
    'unevaluated_item_titles': [],
    'component_scores': {
        'tech_skills': 85.20,
        'experience_depth': 68.00,
        'domain_semantic': 75.00,
        'education': 78.00,
        'language_cert': 75.00,
    },
    'weights_used': {
        'tech_skills': 0.35,
        'experience_depth': 0.30,
        'domain_semantic': 0.20,
        'education': 0.10,
        'language_cert': 0.05,
    },
    'penalty': {
        'missing_must_have_skills': [],
        'missing_must_have_penalty': 0.0,
        'exp_range_shortage_months': 0,
        'exp_range_penalty': 0.0,
        'hard_constraint_violations': [],
        'hard_constraint_penalty': 0.0,
        'job_hopping_penalty': 0.0,
        'employment_gap_penalty': 0.0,
        'keyword_stuffing_penalty': 0.0,
    },
    'reasons': {
        'tech': '5/5 must-have proven.',
        'exp': 'avg top-3: 76.2, avg all: 68.4.',
        'domain': '2/2 domains khớp.',
        'edu': 'bachelor đúng yêu cầu.',
        'lang_cert': 'JD không yêu cầu.',
        'penalty': 'Không có điểm phạt.',
    },
}

_CANDIDATE_DTO = CandidateDTO(
    id=str(uuid.uuid4()),
    full_name='Nguyen Van Test',
    email='test@example.com',
    phone_number='0900111222',
    address=None,
    date_of_birth=None,
    gender=None,
    linked_in_url=None,
    github_url=None,
    portfolio_url=None,
    created_at='2024-01-01T00:00:00',
    updated_at='2024-01-01T00:00:00',
)


def _make_cv_detail(final_score: float | None = 72.45, score: dict | None = None) -> CvDetailDTO:
    return CvDetailDTO(
        id=str(CV_ID),
        recruitment_session_id=SESSION_ID,
        title='Backend Developer',
        summary='Python developer',
        note=None,
        interview_schedule=None,
        total_months_of_experience=36,
        processing_status='COMPLETED',
        status='ACTIVE',
        level='MIDDLE',
        created_at='2024-01-01T00:00:00',
        updated_at='2024-01-01T00:00:00',
        candidate=_CANDIDATE_DTO,
        cv_level=None,
        files=[],
        work_experiences=[],
        educations=[],
        projects=[],
        certificates=[],
        skills=[],
        languages=[],
        final_score=final_score,
        score=score,
    )


def _make_cv_list_item(final_score: float | None = 72.45) -> CvListSummaryDTO:
    return CvListSummaryDTO(
        id=str(CV_ID),
        recruitment_session_id=SESSION_ID,
        title='Backend Developer',
        summary='Python developer',
        total_months_of_experience=36,
        processing_status='COMPLETED',
        status='ACTIVE',
        created_at='2024-01-01T00:00:00',
        updated_at='2024-01-01T00:00:00',
        final_score=final_score,
        candidate=_CANDIDATE_DTO,
        cv_level=None,
        primary_file=None,
        current_work=None,
        skills_preview=[],
        counts=CvListCountsDTO(
            files=0, work_experiences=1, educations=1,
            projects=0, certificates=0, skills=3, languages=1,
        ),
    )


# ---------------------------------------------------------------------------
# Fixtures — CV Detail API
# ---------------------------------------------------------------------------


class _MockDetailLoader(RepositoryCvDetailLoader):
    """Loader trả cứng CvDetailDTO, không cần DB."""

    def __init__(self, dto: CvDetailDTO) -> None:
        self._dto = dto  # type: ignore[misc]

    async def load(self, cv_id: uuid.UUID) -> CvDetailDTO | None:  # type: ignore[override]
        if str(cv_id) == str(CV_ID):
            return self._dto
        return None


@pytest_asyncio.fixture
async def cv_repo() -> MockCvRepository:
    repo = MockCvRepository()
    candidate = Candidate.Builder().with_full_name('Test Candidate').build()
    cv = (
        Cv.Builder()
        .with_id(CV_ID)
        .with_candidate_id(candidate.id)
        .with_recruitment_session_id(SESSION_ID)
        .with_title('Backend Developer')
        .build()
    )
    await repo.create(cv)
    return repo


@pytest.fixture
def detail_client(cv_repo: MockCvRepository) -> TestClient:
    dto = _make_cv_detail(final_score=72.45, score=_SCORE_BREAKDOWN)
    loader = _MockDetailLoader(dto)
    handler = GetCvDetailHandler(cv_repo, loader)  # type: ignore[arg-type]

    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: cv_repo, provides=CvRepositoryABC)
    provider.provide(lambda: loader, provides=RepositoryCvDetailLoader)
    provider.provide(lambda: handler, provides=GetCvDetailHandler)

    container = make_async_container(provider, FastapiProvider())
    app = create_app(container=container, routers=[cv_detail_router])
    register_middlewares(app, include_rate_limit=False)
    app.dependency_overrides[require_interview_participant] = lambda: _MOCK_USER
    return TestClient(app)


# ---------------------------------------------------------------------------
# CV Detail — Tests
# ---------------------------------------------------------------------------


def test_cv_detail_has_final_score(detail_client: TestClient) -> None:
    resp = detail_client.get(f'/api/v1{CV_PREFIX}/{CV_ID}')
    assert resp.status_code == 200
    body = resp.json()['data']
    assert 'final_score' in body
    assert body['final_score'] == 72.45


def test_cv_detail_has_score_breakdown(detail_client: TestClient) -> None:
    resp = detail_client.get(f'/api/v1{CV_PREFIX}/{CV_ID}')
    body = resp.json()['data']
    assert 'score' in body
    score = body['score']
    assert score['final_score'] == 72.45
    assert 'component_scores' in score
    assert 'weights_used' in score
    assert 'reasons' in score
    assert 'penalty' in score


def test_cv_detail_score_component_keys(detail_client: TestClient) -> None:
    resp = detail_client.get(f'/api/v1{CV_PREFIX}/{CV_ID}')
    score = resp.json()['data']['score']
    for key in ('tech_skills', 'experience_depth', 'domain_semantic', 'education', 'language_cert'):
        assert key in score['component_scores'], f'Missing component: {key}'
        assert key in score['weights_used'], f'Missing weight: {key}'


def test_cv_detail_reasons_all_present(detail_client: TestClient) -> None:
    resp = detail_client.get(f'/api/v1{CV_PREFIX}/{CV_ID}')
    reasons = resp.json()['data']['score']['reasons']
    for key in ('tech', 'exp', 'domain', 'edu', 'lang_cert', 'penalty'):
        assert key in reasons, f'Missing reason: {key}'
        assert isinstance(reasons[key], str)


def test_cv_detail_null_score_when_not_scored(cv_repo: MockCvRepository) -> None:
    """CV chưa được chấm điểm phải trả final_score = null, score = null."""
    dto = _make_cv_detail(final_score=None, score=None)
    loader = _MockDetailLoader(dto)
    handler = GetCvDetailHandler(cv_repo, loader)  # type: ignore[arg-type]

    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: cv_repo, provides=CvRepositoryABC)
    provider.provide(lambda: loader, provides=RepositoryCvDetailLoader)
    provider.provide(lambda: handler, provides=GetCvDetailHandler)

    container = make_async_container(provider, FastapiProvider())
    app = create_app(container=container, routers=[cv_detail_router])
    register_middlewares(app, include_rate_limit=False)
    app.dependency_overrides[require_interview_participant] = lambda: _MOCK_USER
    client = TestClient(app)

    resp = client.get(f'/api/v1{CV_PREFIX}/{CV_ID}')
    assert resp.status_code == 200
    body = resp.json()['data']
    assert body['final_score'] is None
    assert body['score'] is None


# ---------------------------------------------------------------------------
# Fixtures — CV List API
# ---------------------------------------------------------------------------


class _MockListCvsHandler(ListCvsHandler):
    """Handler trả cứng list kết quả có final_score."""

    def __init__(self, items: list[CvListSummaryDTO]) -> None:
        self._items = items  # type: ignore[misc]

    async def handle(self, command: ListCvsCommand) -> Ok:  # type: ignore[override]
        return Ok(ListCvsResult(
            items=self._items, total=len(self._items), page=1, page_size=20, skip=0
        ))


@pytest.fixture
def list_client() -> TestClient:
    items = [_make_cv_list_item(final_score=72.45), _make_cv_list_item(final_score=None)]
    handler = _MockListCvsHandler(items)

    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: handler, provides=ListCvsHandler)

    container = make_async_container(provider, FastapiProvider())
    app = create_app(container=container, routers=[cv_list_router])
    register_middlewares(app, include_rate_limit=False)
    app.dependency_overrides[require_interview_participant] = lambda: _MOCK_USER
    return TestClient(app)


# ---------------------------------------------------------------------------
# CV List — Tests
# ---------------------------------------------------------------------------


def test_cv_list_items_have_final_score(list_client: TestClient) -> None:
    resp = list_client.post(
        f'/api/v1{CV_PREFIX}/filter',
        json={'recruitment_session_id': str(SESSION_ID)},
    )
    assert resp.status_code == 200
    items = resp.json()['data']
    assert len(items) == 2
    assert items[0]['final_score'] == 72.45
    assert items[1]['final_score'] is None


def test_cv_list_no_score_field_in_items(list_client: TestClient) -> None:
    """List response không có field 'score' (chỉ final_score)."""
    resp = list_client.post(
        f'/api/v1{CV_PREFIX}/filter',
        json={'recruitment_session_id': str(SESSION_ID)},
    )
    items = resp.json()['data']
    for item in items:
        assert 'score' not in item, 'List response không được trả score breakdown'


def test_cv_list_sort_field_accepts_final_score(list_client: TestClient) -> None:
    """API không từ chối request sort theo final_score."""
    resp = list_client.post(
        f'/api/v1{CV_PREFIX}/filter',
        json={
            'recruitment_session_id': str(SESSION_ID),
            'sort': {'field': 'final_score', 'order': 'desc'},
        },
    )
    assert resp.status_code == 200


def test_cv_list_sort_field_invalid_rejected(list_client: TestClient) -> None:
    """API từ chối sort field không hợp lệ."""
    resp = list_client.post(
        f'/api/v1{CV_PREFIX}/filter',
        json={
            'recruitment_session_id': str(SESSION_ID),
            'sort': {'field': 'invalid_sort_field', 'order': 'desc'},
        },
    )
    assert resp.status_code == 422
