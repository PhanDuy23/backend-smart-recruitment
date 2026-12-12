"""Business tools over the frozen Phase 2 snapshot."""

from collections import Counter
from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Stage = Literal['review', 'screen', 'schedule']
PERIOD_DAYS = 7
RECENT_HOURS = 48
MIN_SAMPLE = 3
MAX_SOURCE_EVENTS = 20
METHOD = 'pi-investigation-v1'

TOOLS = {
    'get_coverage': 'Check completeness, ambiguous chronology, and whether current queues can be observed.',
    'inspect_flow': 'Inspect a stage: current queue age, recent versus old cases, completed waits, and observed arrivals/departures.',
    'inspect_hr_workload': 'Check eligible alternatives and projected workload trade-offs for the whole open session. Counts describe assigned work, never capacity.',
    'inspect_variants': 'Inspect observed variants, repeated screening decisions and missing prerequisites.',
    'compare_sessions': 'Compare intake wait against mature sessions of the same JD in the locked cohort.',
}
HYPOTHESES = {
    'handoff_option': 'Có phương án phân công phù hợp theo tiêu chí cân bằng danh mục',
    'influx': 'Hồ sơ vào bước tăng trong tuần gần nhất',
    'aged_queue': 'Tuổi hàng chờ cao hơn thời gian xử lý đã quan sát',
    'slow_intake': 'Tiếp nhận chậm hơn nhóm phiên cùng JD',
    'rework': 'Có hồ sơ được sàng lọc lại',
    'missing_history': 'Lịch sử ghi nhận còn thiếu hoặc không rõ thứ tự',
}
ACTIONS = {
    'review_handoff': 'So sánh phương án giữ nguyên và bàn giao nguyên phiên với HR Manager.',
    'monitor_arrivals': 'Theo dõi lượng hồ sơ mới và đối chiếu số hồ sơ được xử lý mỗi ngày.',
    'review_old_cases': 'Mở danh sách hồ sơ chờ lâu và kiểm tra bước tiếp theo của từng hồ sơ.',
    'review_intake': 'Rà soát cách tiếp nhận và đối chiếu với các phiên cùng JD.',
    'review_rework': 'Đối chiếu các lần thay đổi kết quả sàng lọc với người phụ trách.',
    'verify_records': 'Kiểm tra các mốc thiếu trong nhật ký trước khi kết luận.',
}
ALLOWED_ACTIONS = {
    'handoff_option': 'review_handoff',
    'influx': 'monitor_arrivals',
    'aged_queue': 'review_old_cases',
    'slow_intake': 'review_intake',
    'rework': 'review_rework',
    'missing_history': 'verify_records',
}


class ToolArgs(BaseModel):
    model_config = ConfigDict(extra='forbid')
    session: str = Field(pattern=r'^S[1-9][0-9]?$')
    stage: Stage | None = None


class Hypothesis(BaseModel):
    model_config = ConfigDict(extra='forbid')
    hypothesis: Literal[
        'handoff_option',
        'influx',
        'aged_queue',
        'slow_intake',
        'rework',
        'missing_history',
    ]
    status: Literal['supported', 'contradicted', 'inconclusive']
    evidence_ref: str = Field(pattern=r'^E[1-9][0-9]?$')
    counter_refs: list[str] = Field(max_length=3)


class Conclusion(BaseModel):
    model_config = ConfigDict(extra='forbid')
    hypotheses: list[Hypothesis] = Field(max_length=4)
    actions: list[
        Literal[
            'review_handoff',
            'monitor_arrivals',
            'review_old_cases',
            'review_intake',
            'review_rework',
            'verify_records',
        ]
    ] = Field(max_length=3)


def _schema(model: type[BaseModel]) -> dict:
    schema = model.model_json_schema()
    definitions = schema.pop('$defs', {})

    def clean(value: object) -> object:
        if isinstance(value, list):
            return [clean(item) for item in value]
        if isinstance(value, dict):
            if '$ref' in value:
                return clean(definitions[value['$ref'].rsplit('/', 1)[-1]])
            return {
                key: clean(item)
                for key, item in value.items()
                if key not in {'title', 'additionalProperties', 'pattern'}
            }
        return value

    return clean(schema)


def declarations(*, coordination: bool = False) -> list[dict]:
    session = {
        'type': 'string',
        'description': 'Alias from the locked scope, such as S1',
    }
    return [
        {
            'name': name,
            'description': description,
            'parametersJsonSchema': {
                'type': 'object',
                'properties': {
                    'session': session,
                    **(
                        {
                            'stage': {
                                'type': 'string',
                                'enum': ['review', 'screen', 'schedule'],
                            }
                        }
                        if name == 'inspect_flow'
                        else {}
                    ),
                },
                'required': ['session', 'stage']
                if name == 'inspect_flow'
                else ['session'],
            },
        }
        for name, description in TOOLS.items()
        if name != ('inspect_variants' if coordination else 'inspect_hr_workload')
    ] + [
        {
            'name': 'submit_conclusion',
            'description': 'Finish with validated hypotheses and action codes. Use only refs returned by the tools.',
            'parametersJsonSchema': _schema(Conclusion),
        }
    ]


def observed_series(
    item: dict, row: dict, as_of: datetime
) -> tuple[dict | None, list[int]]:
    """Reconstruct daily flow for the observed cohort only, from known intervals."""
    events = {
        event['id']: event for event in item['events'] if event['origin'] == 'live'
    }
    intervals = [
        (start, end)
        for _, start, end, _ in row['completed_evidence']
        if start in events and end in events
    ] + [(start, None) for _, start, _ in row['open_evidence'] if start in events]
    if len(intervals) < MIN_SAMPLE or as_of - item['opened'] < timedelta(
        days=2 * PERIOD_DAYS
    ):
        return None, []

    entered: Counter = Counter()
    exited: Counter = Counter()
    opening = 0
    first = as_of - timedelta(days=2 * PERIOD_DAYS)
    evidence = []
    for start, end in intervals:
        begin = events[start]['occurred_at']
        finish = events[end]['occurred_at'] if end is not None else None
        if begin < first and (finish is None or finish >= first):
            opening += 1
        if begin >= first:
            entered[min(13, (begin - first).days)] += 1
        if finish is not None and finish >= first:
            exited[min(13, (finish - first).days)] += 1
        if finish is None or finish >= first:
            evidence.extend([start] if end is None else [start, end])

    days = []
    balance = opening
    for index in range(2 * PERIOD_DAYS):
        balance += entered[index] - exited[index]
        days.append(
            {
                'from': (first + timedelta(days=index)).isoformat(),
                'in': entered[index],
                'out': exited[index],
                'balance': balance,
            }
        )
    return {
        'opening': opening,
        'days': days,
        'interval_samples': len(intervals),
        'recent_in': sum(entered[i] for i in range(PERIOD_DAYS, 2 * PERIOD_DAYS)),
        'previous_in': sum(entered[i] for i in range(PERIOD_DAYS)),
        'scope': 'observed_live_intervals',
    }, evidence


def _flow(item: dict, stage: str, as_of: datetime) -> tuple[dict, list[int]]:
    row = next(
        (row for row in item['inspect_flow']['stages'] if row['stage'] == stage),
        {
            'open_age': None,
            'completed_wait': None,
            'open_evidence': [],
            'completed_evidence': [],
        },
    )
    series, ids = observed_series(item, row, as_of)
    current = row['open_age']
    full_live = item['get_coverage']['live_ordered'] == item['get_coverage']['total']
    count = (
        current['n']
        if current
        else (0 if full_live or item['status'] == 'CLOSED' else None)
    )
    ids.extend(entry[1] for entry in row['open_evidence'])
    ids.extend(
        event_id for entry in row['completed_evidence'] for event_id in entry[1:3]
    )
    starts = {'review': 'import', 'screen': 'accept', 'schedule': 'screening_passed'}
    edges = [
        edge
        for edge in item['inspect_flow']['edges']
        if edge['source'] == starts[stage]
    ]
    for edge in edges:
        ids.extend(eid for _, a, b, _ in edge['evidence'] for eid in (a, b))
    return {
        'transitions': [
            {k: edge[k] for k in ('source', 'target', 'frequency', 'cases')}
            for edge in edges
        ],
        'queue_count': count,
        'queue_age_hours': current,
        'queue_at_least_48h': sum(
            entry[2] >= RECENT_HOURS for entry in row['open_evidence']
        )
        if count is not None
        else None,
        'completed_wait_hours': row['completed_wait'],
        'series': series,
        'bottleneck': row.get('bottleneck'),
        'full_live_coverage': full_live,
    }, ids


def _variants(item: dict) -> tuple[dict, list[int]]:
    variants = item['inspect_variants']
    completions = {'screening_passed', 'screening_rejected'}
    repeated = {
        case
        for variant in variants
        if variant['kind'] in {'completed', 'prefix'}
        and sum(step in completions for step in variant['path']) > 1
        for case in variant['cases']
    }
    ids = [row['event_id'] for row in item['deviations']]
    ids.extend(
        event['id']
        for event in item['events']
        if str(event['cv_id']) in repeated
        and event['activity'] == 'application.intake_action'
    )
    return {
        'variants': [
            {k: row[k] for k in ('path', 'kind', 'count')} for row in variants[:5]
        ],
        'variant_count': len(variants),
        'rework_cases': len(repeated),
        'deviations': len(item['deviations']),
    }, ids


class ToolRegistry:
    def __init__(self, snapshot: dict) -> None:
        self.as_of = snapshot['as_of']
        self.watermark = snapshot['watermark']
        self.sessions = {
            f'S{i}': item for i, item in enumerate(snapshot['sessions'], 1)
        }
        self.evidence: dict[str, dict] = {}

    def run(self, name: str, args: ToolArgs) -> dict:
        if (
            name not in TOOLS
            or args.session not in self.sessions
            or ((name == 'inspect_flow') != (args.stage is not None))
        ):
            return {'error': 'invalid_tool_or_scope'}

        item = self.sessions[args.session]
        coverage = item['get_coverage']
        sources = [(item, [])]
        if name == 'get_coverage':
            metrics = coverage
            sources = [(item, [e['id'] for e in item['events']][:MAX_SOURCE_EVENTS])]
        elif name == 'inspect_flow':
            metrics, ids = _flow(item, args.stage, self.as_of)
            sources = [(item, ids)]
        elif name == 'inspect_hr_workload':
            metrics = item.get('workload', {'available': False})
        elif name == 'inspect_variants':
            metrics, ids = _variants(item)
            sources = [(item, ids)]
        else:
            cohort = [
                p
                for p in self.sessions.values()
                if p['id'] in item['comparison']['peers']
            ]
            metrics = {
                **{k: v for k, v in item['comparison'].items() if k != 'peers'},
                'baseline': item['baseline'],
                'peer_count': len(cohort),
                'peer_aliases': [
                    key for key, value in self.sessions.items() if value in cohort
                ],
            }
            sources = [
                (row, [eid for _, a, b in row['baseline_sources'] for eid in (a, b)])
                for row in [item, *cohort]
            ]
        ref = f'E{len(self.evidence) + 1}'
        public = {
            'evidence_ref': ref,
            'tool': name,
            'session': args.session,
            'stage': args.stage,
            'as_of': self.as_of.isoformat(),
            'method_version': METHOD,
            'coverage': coverage,
            'metrics': metrics,
            'limitations': self._limitations(name, metrics, coverage),
        }
        sources_for_ui = []
        for row, event_ids in sources:
            selected = set(list(dict.fromkeys(event_ids))[:MAX_SOURCE_EVENTS])
            sources_for_ui.append(
                {
                    'session_id': str(row['id']),
                    'title': row['title'],
                    'matched_events': len(set(event_ids)),
                    'events': [
                        {
                            'event_id': event['id'],
                            'activity': event['activity'],
                            'source_table': event['source_table'],
                            'source_id': event['source_id'],
                            'occurred_at': event['occurred_at'].isoformat(),
                            'cv_id': str(event['cv_id']),
                        }
                        for event in row['events']
                        if event['id'] in selected
                    ],
                }
            )
        self.evidence[ref] = {**public, 'sources': sources_for_ui}
        return public

    @staticmethod
    def _limitations(name: str, metrics: dict, coverage: dict) -> list[str]:
        notes = []
        if coverage['ordered'] < coverage['total']:
            notes.append(
                'Một phần hồ sơ thiếu mốc hoặc có timestamp không xác định thứ tự.'
            )
        if name == 'inspect_flow' and not metrics['full_live_coverage']:
            notes.append(
                'Hàng chờ và chuỗi thời gian giới hạn ở hồ sơ có mốc live đủ để quan sát.'
            )
        if name == 'compare_sessions' and metrics['z'] is None:
            notes.append(
                'Nhóm cùng JD thiếu số mẫu hoặc độ phân tán để đánh giá bất thường.'
            )
        return notes


def _predicate(kind: str, evidence: dict) -> bool | None:
    metrics = evidence['metrics']
    coverage = evidence['coverage']
    tool = evidence['tool']
    if kind == 'handoff_option' and tool == 'inspect_hr_workload':
        if not metrics.get('available') or metrics.get('unclassified'):
            return None
        if (
            metrics.get('incomplete_portfolio')
            and not metrics['suggested_alternatives']
        ):
            return None
        return metrics['suggested_alternatives'] > 0
    if kind == 'influx' and tool == 'inspect_flow':
        series = metrics['series']
        if series and series['recent_in'] + series['previous_in'] >= MIN_SAMPLE:
            return series['recent_in'] > series['previous_in']
    if kind == 'aged_queue' and tool == 'inspect_flow':
        return metrics['bottleneck']
    if (
        kind == 'slow_intake'
        and tool == 'compare_sessions'
        and metrics['z'] is not None
    ):
        return metrics['anomaly'] and metrics['z'] > 0
    if (
        kind == 'rework'
        and tool == 'inspect_variants'
        and coverage['ordered'] >= MIN_SAMPLE
    ):
        return metrics['rework_cases'] > 0
    if kind == 'missing_history' and tool == 'get_coverage' and coverage['total']:
        return coverage['ordered'] < coverage['total']
    return None


def validate_conclusion(
    args: Conclusion, registry: ToolRegistry
) -> tuple[list[dict], list[dict], int]:
    valid = []
    for claim in args.hypotheses:
        evidence = registry.evidence.get(claim.evidence_ref)
        if not evidence:
            continue
        expected = {
            'handoff_option': 'inspect_hr_workload',
            'influx': 'inspect_flow',
            'aged_queue': 'inspect_flow',
            'slow_intake': 'compare_sessions',
            'rework': 'inspect_variants',
            'missing_history': 'get_coverage',
        }
        if evidence['tool'] != expected[claim.hypothesis]:
            continue
        value = _predicate(claim.hypothesis, evidence)
        status = (
            'inconclusive'
            if value is None
            else 'supported'
            if value
            else 'contradicted'
        )
        if claim.status != status:
            continue
        counter = []
        for ref in dict.fromkeys(claim.counter_refs):
            alternative = registry.evidence.get(ref)
            if (
                not alternative
                or ref == claim.evidence_ref
                or alternative['session'] != evidence['session']
            ):
                continue
            if (
                alternative['stage']
                and evidence['stage']
                and alternative['stage'] != evidence['stage']
            ):
                continue
            counter.append(ref)
        valid.append(
            {
                **claim.model_dump(),
                'counter_refs': counter,
                'title': HYPOTHESES[claim.hypothesis],
                'session': evidence['session'],
            }
        )
    allowed = {
        ALLOWED_ACTIONS[claim['hypothesis']]
        for claim in valid
        if claim['status'] == 'supported'
    }
    if valid and any(claim['status'] == 'inconclusive' for claim in valid):
        allowed.add('verify_records')
    actions = [
        {'code': code, 'label': ACTIONS[code]}
        for code in dict.fromkeys(args.actions)
        if code in allowed
    ]
    return valid, actions, len(args.hypotheses) - len(valid)
