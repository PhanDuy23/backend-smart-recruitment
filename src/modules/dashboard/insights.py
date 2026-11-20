"""On-demand explanations; operational decisions remain rule based."""

import asyncio
import hashlib
import json
from datetime import UTC, datetime
from time import monotonic

import httpx
from pydantic import BaseModel, ConfigDict, Field

from core.config import settings
from modules.dashboard.service import HrManagerDashboardService

CACHE_LIMIT = 64


class InsightRequest(BaseModel):
    upcoming_days: int = Field(default=3, ge=1, le=30)
    screening_age_hours: int = Field(default=48, ge=1, le=720)


class Explanation(BaseModel):
    model_config = ConfigDict(extra='forbid')
    evidence_id: str = Field(min_length=1, max_length=100)
    explanation: str = Field(min_length=1, max_length=800)


class ModelOutput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    findings: list[Explanation] = Field(min_length=1, max_length=5)


class DashboardInsights:
    def __init__(self, dashboard: HrManagerDashboardService) -> None:
        self.dashboard = dashboard
        self._lock = asyncio.Lock()
        self._cache: dict[str, tuple[float, dict]] = {}

    async def explain(self, request: InsightRequest) -> dict:
        alerts = await self.dashboard.alerts(
            1, 5, request.upcoming_days, request.screening_age_hours, None
        )
        # Explicit allowlist: no candidate data, free-text JD or HR identity.
        facts = []
        for row in alerts['items']:
            for alert in row['alerts']:
                facts.append(  # noqa: PERF401
                    {
                        'evidence_id': f'{row["session_id"]}:{alert["kind"]}',
                        'session_id': str(row['session_id']),
                        'kind': alert['kind'],
                        'severity': alert['severity'],
                        'pending_cvs': row['pending_cvs'],
                        'aged_pending_cvs': row['aged_pending_cvs'],
                        'recommendation': alert['recommendation'],
                    }
                )
        snapshot = {
            **request.model_dump(),
            'total_alert_sessions': alerts['total'],
            'sampled_sessions': len(alerts['items']),
            'facts': facts,
        }
        key = hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()
        async with self._lock:
            cached = self._cache.get(key)
            if cached and cached[0] > monotonic():
                return {**cached[1], 'cached': True}
            result = {
                'source': 'RULE_BASED',
                'cached': False,
                'generated_at': datetime.now(UTC).isoformat(),
                'total_alert_sessions': alerts['total'],
                'sampled_sessions': len(alerts['items']),
                'findings': [
                    dict(fact, explanation=fact['recommendation']) for fact in facts[:5]
                ],
                'fallback_reason': None,
            }
            if facts:
                try:
                    output = await self._generate(snapshot)
                    by_id = {fact['evidence_id']: fact for fact in facts}
                    ids = [item.evidence_id for item in output.findings]
                    if len(set(ids)) != len(ids) or any(i not in by_id for i in ids):
                        raise ValueError  # noqa: TRY301  # Evidence must belong to this snapshot.
                    result['findings'] = [
                        dict(by_id[item.evidence_id], explanation=item.explanation)
                        for item in output.findings
                    ]
                    result['source'] = 'GEMINI'
                except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
                    result['fallback_reason'] = 'AI_UNAVAILABLE'
            # Bounded process-local cache, including failures to avoid retry storms.
            self._cache = {k: v for k, v in self._cache.items() if v[0] > monotonic()}
            if len(self._cache) >= CACHE_LIMIT:
                self._cache.pop(next(iter(self._cache)))
            self._cache[key] = (monotonic() + 300, result)
            return result

    async def _generate(self, snapshot: dict) -> ModelOutput:
        config = settings.extraction
        key = config.api_key.get_secret_value()
        if not key:
            raise ValueError
        prompt = (
            'Giải thích cảnh báo tuyển dụng bằng tiếng Việt, ngắn gọn. '
            'Chỉ dùng dữ kiện cung cấp; không suy đoán nguyên nhân, không đánh giá '
            'năng lực HR, không tự quyết định tuyển dụng. Chỉ phân tích mẫu phiên '
            'được cung cấp, không coi mẫu là toàn hệ thống. Mỗi nhận định phải dùng '
            'evidence_id có sẵn. Không tự thêm số liệu. Tối đa 5 nhận định. Dữ liệu: '
            + json.dumps(snapshot, ensure_ascii=False)
        )
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                f'https://generativelanguage.googleapis.com/v1beta/models/{config.model}:generateContent',
                headers={'x-goog-api-key': key},
                json={
                    'contents': [{'parts': [{'text': prompt}]}],
                    'generationConfig': {
                        'temperature': 0.1,
                        'maxOutputTokens': 2048,
                        'responseMimeType': 'application/json',
                        'responseJsonSchema': ModelOutput.model_json_schema(),
                        **(
                            {'thinkingConfig': {'thinkingBudget': 0}}
                            if config.model == 'gemini-2.5-flash'
                            else {}
                        ),
                    },
                },
            )
            response.raise_for_status()
            candidate = response.json()['candidates'][0]
            if candidate.get('finishReason') != 'STOP':
                raise ValueError
            text = ''.join(p.get('text', '') for p in candidate['content']['parts'])
            return ModelOutput.model_validate_json(text)
