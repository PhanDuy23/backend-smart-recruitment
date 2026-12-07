"""API-level tests cho job_description v2 — hm_api và hr_api.

Dùng TestClient + dependency_overrides để bypass auth,
mock service bằng SimpleNamespace để không cần DB thật.
"""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from dishka import Provider, Scope, make_async_container
from dishka.integrations.fastapi import FastapiProvider
from fastapi.testclient import TestClient

from core.app import create_app, register_middlewares
from modules.job_description.api.hm_api import router as hm_router, _require_hiring_manager
from modules.job_description.api.hr_api import router as hr_router
from modules.job_description.dtos import (
    CertificationsRequirementDTO,
    ContactInfoDTO,
    EducationRequirementDTO,
    ExperienceRangeDTO,
    JdResponse,
    ScoringWeightsDTO,
    SkillsConfigResponseDTO,
    WorkplaceDTO,
)
from modules.job_description.errors import JdDomainError
from modules.job_description.services.hm_service import HiringManagerJdService
from modules.job_description.services.hr_service import HrManagerJdService
from modules.users.domain.enums import Role
from modules.auth.presentation.dependencies import require_hr_manager


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _jd_response(**overrides) -> JdResponse:
    base = dict(
        id=uuid4(),
        role='Backend Developer',
        level='Middle',
        workplace=WorkplaceDTO(employment_type='FULL_TIME', work_mode='HYBRID', work_location='Hà Nội'),
        experience_range=ExperienceRangeDTO(min_experience_months=24, max_experience_months=48),
        skills_config=SkillsConfigResponseDTO(
            must_have_skills=[],
            nice_to_have_skills=[],
        ),
        domains=['Fintech'],
        technical_focus=['API Design'],
        description='Develop RESTful APIs',
        benefits=None,
        education=EducationRequirementDTO(),
        languages=[],
        certifications=CertificationsRequirementDTO(),
        scoring_weights=ScoringWeightsDTO(),
        contact_info=ContactInfoDTO(),
        status='DRAFT',
        parse_status='PENDING',
        reason=None,
        created_by=uuid4(),
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    base.update(overrides)
    return JdResponse(**base)


def _make_hm_client(hm_service: HiringManagerJdService) -> TestClient:
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: hm_service, provides=HiringManagerJdService)
    container = make_async_container(provider, FastapiProvider())
    app = create_app(container=container, routers=[hm_router])
    register_middlewares(app, include_rate_limit=False)
    actor = SimpleNamespace(id=uuid4(), role=Role.HIRING_MANAGER)
    app.dependency_overrides[_require_hiring_manager] = lambda: actor
    return TestClient(app), actor


def _make_hr_client(hr_service: HrManagerJdService) -> TestClient:
    provider = Provider(scope=Scope.APP)
    provider.provide(lambda: hr_service, provides=HrManagerJdService)
    container = make_async_container(provider, FastapiProvider())
    app = create_app(container=container, routers=[hr_router])
    register_middlewares(app, include_rate_limit=False)
    actor = SimpleNamespace(id=uuid4(), role=Role.HR_MANAGER)
    app.dependency_overrides[require_hr_manager] = lambda: actor
    return TestClient(app), actor


PREFIX_HM = '/api/v1/hiring-manager/jds'
PREFIX_HR = '/api/v1/hr-manager/jds'


# ---------------------------------------------------------------------------
# HM API — POST / (create)
# ---------------------------------------------------------------------------

def test_create_jd_returns_201():
    jd = _jd_response()
    svc = SimpleNamespace(create=AsyncMock(return_value=jd))
    client, _ = _make_hm_client(svc)

    resp = client.post(PREFIX_HM, json={
        'role': 'Backend Developer',
        'level': 'Middle',
        'description': 'Build APIs',
        'skills_config': {
            'must_have_skills': [{'name': 'Python', 'canonical': 'python'}],
            'nice_to_have_skills': [],
        },
    })
    assert resp.status_code == 201
    body = resp.json()
    assert body['success'] is True
    assert body['data']['role'] == 'Backend Developer'


def test_create_jd_missing_role_returns_422():
    svc = SimpleNamespace(create=AsyncMock())
    client, _ = _make_hm_client(svc)

    resp = client.post(PREFIX_HM, json={'level': 'Middle'})
    assert resp.status_code == 422


def test_create_jd_extra_field_ignored():
    """Field thừa bị bỏ qua (extra='ignore') — request vẫn thành công."""
    jd = _jd_response()
    svc = SimpleNamespace(create=AsyncMock(return_value=jd))
    client, _ = _make_hm_client(svc)

    resp = client.post(PREFIX_HM, json={
        'role': 'Dev',
        'contact_email': 'hr@co.com',  # field không thuộc CreateJdRequest
    })
    assert resp.status_code == 201
    sent_dto = svc.create.call_args.args[1]
    assert sent_dto.role == 'Dev'
    assert not hasattr(sent_dto, 'contact_email')


def test_create_jd_contact_info_ignored():
    """contact_info không thuộc CreateJdRequest — bị bỏ qua, không 422."""
    jd = _jd_response()
    svc = SimpleNamespace(create=AsyncMock(return_value=jd))
    client, _ = _make_hm_client(svc)

    resp = client.post(PREFIX_HM, json={
        'role': 'Dev',
        'contact_info': {'contact_email': 'hr@co.com'},
    })
    assert resp.status_code == 201
    assert svc.create.await_count == 1


# ---------------------------------------------------------------------------
# HM API — GET /
# ---------------------------------------------------------------------------

def test_list_jds_returns_200():
    jd = _jd_response()
    svc = SimpleNamespace(
        list_jds=AsyncMock(return_value={'items': [jd], 'total': 1, 'page': 1, 'page_size': 20})
    )
    client, _ = _make_hm_client(svc)

    resp = client.get(PREFIX_HM)
    assert resp.status_code == 200
    assert resp.json()['data']['total'] == 1


def test_list_jds_pagination_params():
    svc = SimpleNamespace(
        list_jds=AsyncMock(return_value={'items': [], 'total': 0, 'page': 2, 'page_size': 10})
    )
    client, _ = _make_hm_client(svc)

    resp = client.get(f'{PREFIX_HM}?page=2&page_size=10')
    assert resp.status_code == 200
    svc.list_jds.assert_awaited_once()
    args = svc.list_jds.call_args
    assert args[0][1] == 2   # page
    assert args[0][2] == 10  # page_size


# ---------------------------------------------------------------------------
# HM API — GET /{id}
# ---------------------------------------------------------------------------

def test_get_jd_returns_200():
    jd = _jd_response()
    svc = SimpleNamespace(get_jd=AsyncMock(return_value=jd))
    client, _ = _make_hm_client(svc)

    resp = client.get(f'{PREFIX_HM}/{jd.id}')
    assert resp.status_code == 200
    assert resp.json()['data']['id'] == str(jd.id)


def test_get_jd_not_found_returns_404():
    svc = SimpleNamespace(get_jd=AsyncMock(side_effect=JdDomainError(404, 'Not found')))
    client, _ = _make_hm_client(svc)

    resp = client.get(f'{PREFIX_HM}/{uuid4()}')
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# HM API — PATCH /{id}
# ---------------------------------------------------------------------------

def test_update_jd_returns_200():
    jd = _jd_response(role='Updated Role')
    svc = SimpleNamespace(update=AsyncMock(return_value=jd))
    client, _ = _make_hm_client(svc)

    resp = client.patch(f'{PREFIX_HM}/{jd.id}', json={'role': 'Updated Role'})
    assert resp.status_code == 200
    assert resp.json()['data']['role'] == 'Updated Role'


def test_update_jd_empty_body_returns_422():
    svc = SimpleNamespace(update=AsyncMock())
    client, _ = _make_hm_client(svc)

    resp = client.patch(f'{PREFIX_HM}/{uuid4()}', json={})
    assert resp.status_code == 422


def test_update_jd_locked_returns_409():
    svc = SimpleNamespace(
        update=AsyncMock(side_effect=JdDomainError(409, 'JD đã gửi, không thể sửa.'))
    )
    client, _ = _make_hm_client(svc)

    resp = client.patch(f'{PREFIX_HM}/{uuid4()}', json={'role': 'New'})
    assert resp.status_code == 409


# ---------------------------------------------------------------------------
# HM API — POST /{id}/submit
# ---------------------------------------------------------------------------

def test_submit_jd_returns_200():
    jd = _jd_response(status='PENDING_COMPLETION')
    svc = SimpleNamespace(submit=AsyncMock(return_value=jd))
    client, _ = _make_hm_client(svc)

    resp = client.post(f'{PREFIX_HM}/{jd.id}/submit')
    assert resp.status_code == 200
    assert resp.json()['data']['status'] == 'PENDING_COMPLETION'


def test_submit_jd_missing_role_returns_422():
    svc = SimpleNamespace(
        submit=AsyncMock(side_effect=JdDomainError(422, 'role không được trống'))
    )
    client, _ = _make_hm_client(svc)

    resp = client.post(f'{PREFIX_HM}/{uuid4()}/submit')
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# HM API — DELETE /{id}
# ---------------------------------------------------------------------------

def test_delete_jd_returns_200():
    svc = SimpleNamespace(delete=AsyncMock(return_value=None))
    client, _ = _make_hm_client(svc)

    resp = client.delete(f'{PREFIX_HM}/{uuid4()}')
    assert resp.status_code == 200
    assert resp.json()['success'] is True


def test_delete_jd_not_draft_returns_409():
    svc = SimpleNamespace(
        delete=AsyncMock(side_effect=JdDomainError(409, 'Chỉ được xóa bản nháp.'))
    )
    client, _ = _make_hm_client(svc)

    resp = client.delete(f'{PREFIX_HM}/{uuid4()}')
    assert resp.status_code == 409


# ---------------------------------------------------------------------------
# HM API — POST /auto-fill
# ---------------------------------------------------------------------------

def test_auto_fill_returns_200():
    jd = _jd_response()
    svc = SimpleNamespace(auto_fill=AsyncMock(return_value=jd))
    client, _ = _make_hm_client(svc)

    resp = client.post(f'{PREFIX_HM}/auto-fill', json={
        'description': 'Cần tuyển Backend Developer 2 năm kinh nghiệm Python và FastAPI.'
    })
    assert resp.status_code == 200
    assert resp.json()['data']['role'] == 'Backend Developer'


def test_auto_fill_short_description_returns_422():
    svc = SimpleNamespace(auto_fill=AsyncMock())
    client, _ = _make_hm_client(svc)

    resp = client.post(f'{PREFIX_HM}/auto-fill', json={'description': 'short'})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# HR API — GET /
# ---------------------------------------------------------------------------

def test_hr_list_jds_returns_200():
    jd = _jd_response(status='PENDING_COMPLETION')
    svc = SimpleNamespace(
        list_jds=AsyncMock(return_value={'items': [jd], 'total': 1, 'page': 1, 'page_size': 20})
    )
    client, _ = _make_hr_client(svc)

    resp = client.get(PREFIX_HR)
    assert resp.status_code == 200
    assert resp.json()['data']['total'] == 1


# ---------------------------------------------------------------------------
# HR API — GET /session-summaries
# ---------------------------------------------------------------------------

def test_hr_session_summaries_returns_200():
    jd_id = uuid4()
    svc = SimpleNamespace(
        session_summaries=AsyncMock(return_value=[
            {'jd_id': jd_id, 'total': 1, 'session': {'id': uuid4(), 'status': 'OPEN'}}
        ])
    )
    client, _ = _make_hr_client(svc)

    resp = client.get(f'{PREFIX_HR}/session-summaries?jd_ids={jd_id}')
    assert resp.status_code == 200
    assert resp.json()['data'][0]['total'] == 1


def test_hr_session_summaries_no_jd_ids_returns_422():
    svc = SimpleNamespace(session_summaries=AsyncMock())
    client, _ = _make_hr_client(svc)

    resp = client.get(f'{PREFIX_HR}/session-summaries')
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# HR API — PATCH /{id}/recruitment-info
# ---------------------------------------------------------------------------

def test_hr_update_recruitment_info_returns_200():
    jd = _jd_response(status='PENDING_COMPLETION', benefits='Good benefits')
    svc = SimpleNamespace(update_recruitment_info=AsyncMock(return_value=jd))
    client, _ = _make_hr_client(svc)

    resp = client.patch(f'{PREFIX_HR}/{jd.id}/recruitment-info', json={
        'benefits': 'Good benefits',
        'contact_email': 'hr@company.com',
    })
    assert resp.status_code == 200
    assert resp.json()['data']['benefits'] == 'Good benefits'


def test_hr_update_recruitment_info_empty_body_returns_422():
    svc = SimpleNamespace(update_recruitment_info=AsyncMock())
    client, _ = _make_hr_client(svc)

    resp = client.patch(f'{PREFIX_HR}/{uuid4()}/recruitment-info', json={})
    assert resp.status_code == 422


def test_hr_update_recruitment_info_invalid_phone_returns_422():
    svc = SimpleNamespace(update_recruitment_info=AsyncMock())
    client, _ = _make_hr_client(svc)

    resp = client.patch(f'{PREFIX_HR}/{uuid4()}/recruitment-info', json={
        'contact_phone': 'not-a-phone'
    })
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# HR API — PATCH /{id}/status
# ---------------------------------------------------------------------------

def test_hr_update_status_complete_returns_200():
    jd = _jd_response(status='COMPLETED')
    svc = SimpleNamespace(update_status=AsyncMock(return_value=jd))
    client, _ = _make_hr_client(svc)

    resp = client.patch(f'{PREFIX_HR}/{jd.id}/status', json={'status': 'COMPLETED'})
    assert resp.status_code == 200
    assert resp.json()['data']['status'] == 'COMPLETED'


def test_hr_update_status_approve_returns_200():
    jd = _jd_response(status='APPROVED')
    svc = SimpleNamespace(update_status=AsyncMock(return_value=jd))
    client, _ = _make_hr_client(svc)

    resp = client.patch(f'{PREFIX_HR}/{jd.id}/status', json={
        'status': 'APPROVED', 'reason': 'All good.'
    })
    assert resp.status_code == 200


def test_hr_update_status_reject_missing_reason_returns_422():
    svc = SimpleNamespace(update_status=AsyncMock())
    client, _ = _make_hr_client(svc)

    resp = client.patch(f'{PREFIX_HR}/{uuid4()}/status', json={'status': 'REJECTED'})
    assert resp.status_code == 422


def test_hr_update_status_request_changes_missing_reason_returns_422():
    svc = SimpleNamespace(update_status=AsyncMock())
    client, _ = _make_hr_client(svc)

    resp = client.patch(f'{PREFIX_HR}/{uuid4()}/status', json={'status': 'REQUESTED_CHANGES'})
    assert resp.status_code == 422


def test_hr_update_status_invalid_transition_returns_409():
    svc = SimpleNamespace(
        update_status=AsyncMock(side_effect=JdDomainError(409, 'Transition không hợp lệ.'))
    )
    client, _ = _make_hr_client(svc)

    resp = client.patch(f'{PREFIX_HR}/{uuid4()}/status', json={'status': 'APPROVED'})
    assert resp.status_code == 409


def test_hr_update_status_invalid_status_value_returns_422():
    svc = SimpleNamespace(update_status=AsyncMock())
    client, _ = _make_hr_client(svc)

    resp = client.patch(f'{PREFIX_HR}/{uuid4()}/status', json={'status': 'PUBLISHED'})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# HR API — GET /{id}/history
# ---------------------------------------------------------------------------

def test_hr_get_history_returns_200():
    svc = SimpleNamespace(
        get_history=AsyncMock(return_value={'items': [], 'total': 0, 'page': 1, 'page_size': 20})
    )
    client, _ = _make_hr_client(svc)

    resp = client.get(f'{PREFIX_HR}/{uuid4()}/history')
    assert resp.status_code == 200
    assert resp.json()['data']['total'] == 0
