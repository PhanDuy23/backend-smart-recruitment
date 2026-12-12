"""Exercise adaptive tool dispatch and validate evidence on two synthetic queue profiles."""

import json
import os
from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
import pytest

from core.config import settings
from modules.process_intelligence.investigation_agent import (
    GeminiInvestigator,
    Investigation,
)
from modules.process_intelligence.investigation_tools import observed_series
from modules.process_intelligence.mining import analyze

CUTOFF = datetime(2026, 12, 11, tzinfo=UTC)


def snapshot(*, influx: bool) -> dict:
    opened = CUTOFF - timedelta(days=25)
    rows = []

    def event(case: int, ago: int, action: str) -> None:
        rows.append(
            {
                'id': len(rows) + 1,
                'cv_id': case,
                'activity': 'application.imported'
                if action == 'import'
                else 'application.intake_action',
                'facts': {'action': action},
                'occurred_at': CUTOFF - timedelta(hours=ago),
                'source_table': 'fixture',
                'source_id': str(len(rows) + 1),
                'origin': 'live',
            }
        )

    for case in range(1, 6):
        event(case, 230 + case, 'import')
        event(case, 200 + case, 'accept')
    for case in range(7, 13):
        event(case, 10 + case if influx else 200 + case, 'import')
    result = analyze(rows, 11, CUTOFF, opened, is_open=True)
    item = {
        'id': UUID(int=1),
        'title': 'Synthetic position',
        'opened': opened,
        'status': 'OPEN',
        'events': rows,
        'total': 11,
        'comparison': {'peers': [], 'z': None, 'anomaly': None},
        **result,
    }
    return {'as_of': CUTOFF, 'watermark': len(rows), 'sessions': [item]}


def reply(name: str, args: dict) -> dict:
    return {
        'candidates': [
            {
                'content': {
                    'role': 'model',
                    'parts': [
                        {
                            'functionCall': {
                                'name': name,
                                'args': args,
                                'id': 'call-id',
                            },
                            'thoughtSignature': 'opaque',
                        }
                    ],
                }
            }
        ],
        'usageMetadata': {'totalTokenCount': 100},
    }


async def checkpoint(_: dict) -> bool:
    return True


@pytest.mark.parametrize('influx', [True, False])
@pytest.mark.asyncio
async def test_chain_changes_with_evidence(influx):
    path = []
    valid = 'influx' if influx else 'aged_queue'
    expected_tool = 'get_coverage' if influx else 'compare_sessions'

    async def generate(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        turn = len(path)
        if turn == 0:
            name, args = 'inspect_flow', {'session': 'S1', 'stage': 'review'}
        elif turn == 1:
            prev, answer = payload['contents'][-2:]
            assert prev['parts'][0]['thoughtSignature'] == 'opaque'
            part = answer['parts'][0]['functionResponse']
            assert part['id'] == 'call-id'
            metrics = part['response']['metrics']
            assert metrics['queue_count'] == 6
            improved = metrics['series']['recent_in'] > metrics['series']['previous_in']
            assert improved is influx
            name, args = (
                ('get_coverage' if improved else 'compare_sessions'),
                {'session': 'S1'},
            )
        else:
            name = 'submit_conclusion'
            args = {
                'hypotheses': [
                    {
                        'hypothesis': valid,
                        'status': 'supported',
                        'evidence_ref': 'E1',
                        'counter_refs': ['E2'],
                    },
                    {
                        'hypothesis': 'aged_queue' if influx else 'influx',
                        'status': 'contradicted',
                        'evidence_ref': 'E1',
                        'counter_refs': [],
                    },
                ],
                'actions': ['monitor_arrivals' if influx else 'review_old_cases'],
            }
        path.append(name)
        return httpx.Response(200, json=reply(name, args))

    agent = Investigation(snapshot(influx=influx))
    model = GeminiInvestigator(
        settings.investigation, transport=httpx.MockTransport(generate)
    )
    assert await agent.run(model, 'queue', 'review', checkpoint) == 'completed'
    assert path == ['inspect_flow', expected_tool, 'submit_conclusion']
    assert agent.result['findings'][1]['status'] == 'contradicted'
    assert agent.result['findings'][0]['counter_refs'] == ['E2']
    assert agent.view()['tokens'] == 300
    assert agent.registry.evidence['E1']['sources'][0]['events']


def test_series_missing_intervals_are_unknown():
    empty, ids = observed_series(
        snapshot(influx=False)['sessions'][0],
        {'completed_evidence': [], 'open_evidence': []},
        CUTOFF,
    )
    assert empty is None
    assert ids == []


@pytest.mark.asyncio
async def test_invalid_scope_forged_reference_wrong_direction_and_timeout():
    calls = iter(
        [
            ('inspect_flow', {'session': 'S9', 'stage': 'review'}),
            ('inspect_flow', {'session': 'S1', 'stage': 'review'}),
            (
                'submit_conclusion',
                {
                    'hypotheses': [
                        {
                            'hypothesis': 'influx',
                            'status': 'supported',
                            'evidence_ref': 'E8',
                            'counter_refs': [],
                        },
                        {
                            'hypothesis': 'aged_queue',
                            'status': 'supported',
                            'evidence_ref': 'E1',
                            'counter_refs': [],
                        },
                    ],
                    'actions': ['review_old_cases'],
                },
            ),
        ]
    )

    async def generate(request: httpx.Request) -> httpx.Response:
        call = next(calls, None)
        if call is None:
            message = 'timeout'
            raise httpx.ReadTimeout(message, request=request)
        return httpx.Response(200, json=reply(*call))

    agent = Investigation(snapshot(influx=True))
    model = GeminiInvestigator(
        settings.investigation, transport=httpx.MockTransport(generate)
    )
    assert await agent.run(model, 'queue', 'review', checkpoint) == 'partial'
    assert agent.steps[0]['status'] == 'rejected'
    assert agent.steps[1]['status'] == 'executed'
    assert agent.result['discarded_findings'] == 2
    assert agent.result['findings'] == []
    assert agent.result['actions'] == []


@pytest.mark.asyncio
async def test_insufficient_evidence():
    calls = iter(
        [
            ('compare_sessions', {'session': 'S1'}),
            (
                'submit_conclusion',
                {
                    'hypotheses': [
                        {
                            'hypothesis': 'slow_intake',
                            'status': 'inconclusive',
                            'evidence_ref': 'E1',
                            'counter_refs': [],
                        }
                    ],
                    'actions': ['verify_records'],
                },
            ),
        ]
    )
    model = GeminiInvestigator(
        settings.investigation,
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, json=reply(*next(calls)))
        ),
    )
    agent = Investigation(snapshot(influx=False))
    assert (
        await agent.run(model, 'benchmark', 'review', checkpoint) == 'insufficient_data'
    )


@pytest.mark.skipif(
    os.getenv('PI_LIVE_GEMINI_TEST') != '1',
    reason='explicit opt-in to bounded live Gemini calls',
)
@pytest.mark.asyncio
@pytest.mark.parametrize('influx', [True, False])
async def test_live_gemini(influx: bool) -> None:
    key = settings.investigation.api_key
    if not key.get_secret_value().strip():
        # Test-only fallback. The deployed agent never shares the extraction key automatically.
        key = settings.extraction.api_key
    config = settings.investigation.model_copy(update={'api_key': key})
    agent = Investigation(snapshot(influx=influx))
    status = await agent.run(GeminiInvestigator(config), 'queue', 'review', checkpoint)
    view = agent.view()
    print(  # noqa: T201 - sanitized opt-in transcript
        json.dumps(
            {
                'influx': influx,
                'status': status,
                'steps': view['steps'],
                'tokens': view['tokens'],
                'elapsed_ms': view['elapsed_ms'],
                'model_calls': view['model_calls'],
                'findings': view['findings'],
                'limitations': view['limitations'],
            },
            ensure_ascii=True,
        )
    )
    assert view['evidence']
    assert status == 'completed'
    findings = {
        finding['hypothesis']: finding['status'] for finding in view['findings']
    }
    assert findings.get('influx' if influx else 'aged_queue') == 'supported'
    if influx:
        assert findings.get('aged_queue') != 'supported'
    else:
        assert findings.get('influx') == 'contradicted'


@pytest.mark.asyncio
async def test_empty_observation_terminates_before_gemini():
    report = snapshot(influx=True)
    report['sessions'][0]['get_coverage']['observed'] = 0
    agent = Investigation(report)
    assert (
        await agent.run(
            GeminiInvestigator(settings.investigation), 'coverage', 'review', checkpoint
        )
        == 'insufficient_data'
    )
    assert agent.calls == 0
