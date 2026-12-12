"""Serve the disposable test API over stdin for the cross-repo browser test."""

import json
import os
import sys

from test_operations import isolated_client


def respond(value):
    print('OPS ' + json.dumps(value), flush=True)  # noqa: T201 - browser test IPC


if __name__ == '__main__':
    fixture = isolated_client
    if os.environ.get('OPS_PHASE2_E2E') == '1':
        from core.config import settings
        from tests.process_intelligence.test_coordination import demo_client

        fixture = demo_client
        if not settings.investigation.api_key.get_secret_value():
            settings.investigation.api_key = settings.extraction.api_key
    with fixture() as client:
        respond({'ready': True})
        for line in sys.stdin:
            req = json.loads(line)
            if req.get('stop'):
                break
            try:
                response = client.request(req['method'], req['path'], json=req['body'])
                respond(
                    {
                        'id': req['id'],
                        'status': response.status_code,
                        'json': response.json(),
                    }
                )
            except Exception as error:
                respond(
                    {'id': req['id'], 'status': 500, 'json': {'detail': str(error)}}
                )
