from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest

from modules.email_cv.routing import RoutingHint, resolve_route, routing_hint
from modules.users.domain.enums import Role

MAILBOX = 'recruitment@gmail.com'


@pytest.mark.parametrize(
    ('headers', 'code', 'reason'),
    [
        (
            [{'name': 'To', 'value': 'Jobs <recruitment+BE001@gmail.com>'}],
            'be001',
            'RECIPIENT_ALIAS',
        ),
        (
            [
                {'name': 'To', 'value': MAILBOX},
                {'name': 'Subject', 'value': '[FE001] Application'},
            ],
            'fe001',
            'SUBJECT_CODE',
        ),
        (
            [
                {'name': 'Delivered-To', 'value': 'recruitment+be001@gmail.com'},
                {'name': 'To', 'value': MAILBOX},
            ],
            'be001',
            'RECIPIENT_ALIAS',
        ),
        ([{'name': 'To', 'value': 'other+be001@gmail.com'}], None, 'MISSING_CODE'),
        (
            [{'name': 'To', 'value': 'recruitment+be001@other.com'}],
            None,
            'MISSING_CODE',
        ),
        (
            [
                {'name': 'To', 'value': 'recruitment+be001@gmail.com'},
                {'name': 'Cc', 'value': 'recruitment+fe001@gmail.com'},
            ],
            None,
            'AMBIGUOUS_RECIPIENT_OR_SUBJECT',
        ),
        (
            [
                {'name': 'To', 'value': 'recruitment+be001@gmail.com'},
                {'name': 'Subject', 'value': '[FE001] CV'},
            ],
            None,
            'RECIPIENT_SUBJECT_CONFLICT',
        ),
        ([{'name': 'To', 'value': MAILBOX}], None, 'MISSING_CODE'),
        (
            [{'name': 'Subject', 'value': '[BE001] [FE001] CV'}],
            None,
            'AMBIGUOUS_RECIPIENT_OR_SUBJECT',
        ),
    ],
)
def test_routing_hint(headers, code, reason):
    result = routing_hint(headers, MAILBOX)
    assert (result.code, result.reason) == (code, reason)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ('state', 'jd_status', 'hr_role', 'expected'),
    [
        ('OPEN', 'APPROVED', Role.HR, 'PENDING_REVIEW'),
        ('CLOSED', 'APPROVED', Role.HR, 'UNCLASSIFIED'),
        ('OPEN', 'PENDING', Role.HR, 'UNCLASSIFIED'),
        ('OPEN', 'APPROVED', Role.HIRING_MANAGER, 'UNASSIGNED'),
    ],
)
async def test_session_and_hr_must_be_eligible(state, jd_status, hr_role, expected):
    recruitment = SimpleNamespace(
        id=uuid4(), assigned_hr_id=uuid4(), status=state, application_deadline=None
    )
    hr = SimpleNamespace(
        id=recruitment.assigned_hr_id, role=hr_role, is_active=True, deleted_at=None
    )
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=Mock(first=Mock(return_value=(recruitment, jd_status)))
        ),
        get=AsyncMock(return_value=hr),
    )
    route = await resolve_route(session, RoutingHint('be001', (), 'RECIPIENT_ALIAS'))
    assert route.status == expected
    if expected == 'PENDING_REVIEW':
        assert route.assigned_hr_id == hr.id
        assert route.session_id == recruitment.id
    else:
        assert route.assigned_hr_id is None


@pytest.mark.asyncio
async def test_unknown_code_does_not_assign_hr():
    session = SimpleNamespace(
        execute=AsyncMock(return_value=Mock(first=Mock(return_value=None)))
    )
    route = await resolve_route(session, RoutingHint('unknown', (), 'RECIPIENT_ALIAS'))
    assert route.status == 'UNCLASSIFIED'
    assert route.session_id is None
    assert route.reason == 'UNKNOWN_CODE'


@pytest.mark.asyncio
async def test_import_persists_route_and_duplicate_does_not_upload(monkeypatch):
    import base64
    from unittest.mock import MagicMock
    from modules.email_cv.routing import IntakeRoute
    from modules.email_cv.sync import GmailCvSyncService

    session = MagicMock()
    session.bind.dialect.name = 'postgresql'
    session.execute = AsyncMock()
    session.get = AsyncMock(return_value=None)
    session.begin.return_value.__aenter__ = AsyncMock()
    factory = MagicMock()
    factory.return_value.__aenter__.return_value = session
    oauth = SimpleNamespace(
        config=SimpleNamespace(mailbox=MAILBOX),
        conn=SimpleNamespace(async_sessionmaker=factory),
    )
    storage = SimpleNamespace(
        config=SimpleNamespace(prefix='cv/email', bucket='test'), put=AsyncMock()
    )
    route = IntakeRoute(uuid4(), uuid4(), 'PENDING_REVIEW', 'RECIPIENT_ALIAS')
    resolver = AsyncMock(return_value=route)
    monkeypatch.setattr('modules.email_cv.sync.resolve_route', resolver)
    service = GmailCvSyncService(oauth, storage)
    headers = {'to': 'recruitment+be001@gmail.com', 'subject': '[BE001] CV'}
    part = {
        'partId': '1',
        'body': {'data': base64.urlsafe_b64encode(b'%PDF-1.4 test').decode()},
    }
    result = await service.import_part(
        '', 'message-1', '0', part, 'cv.pdf', headers, uuid4()
    )
    marker = session.add.call_args.args[0]
    assert marker.recruitment_session_id == route.session_id
    assert marker.intake_status == 'PENDING_REVIEW'
    assert result['status'] == 'imported'
    assert result['assigned_hr_id'] == str(route.assigned_hr_id)
    assert 'recruitment+be001@gmail.com' in marker.recipient_addresses
    session.get.return_value = marker
    dup = await service.import_part(
        '', 'message-1', '0', part, 'cv.pdf', headers, uuid4()
    )
    assert dup == {'status': 'skipped', 'reason': 'Already imported.'}
    assert storage.put.await_count == 1
    assert resolver.await_count == 1
