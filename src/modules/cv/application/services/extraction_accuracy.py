"""Compare extraction baseline (AI) vs current CV detail (human ground truth)."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from modules.cv.application.services.extraction_baseline import build_extraction_baseline
from modules.cv.application.services.extraction_field_groups import (
    EXPERIENCE_TIME,
    FIELD_GROUP_LABELS,
    IDENTITY_CONTACT,
    LIST_SECTIONS,
    WORK_ENTITY_FIELDS,
    field_id,
)
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO

ENTITY_MATCH_THRESHOLD = 0.45
DEFAULT_MONTHS_TOLERANCE = 2
_WS = re.compile(r'\s+')


def _normalize_text(value: Any) -> str:
    if value is None:
        return ''
    text = str(value).strip().lower()
    text = unicodedata.normalize('NFD', text)
    text = ''.join(ch for ch in text if unicodedata.category(ch) != 'Mn')
    return _WS.sub(' ', text)


def _normalize_date(value: Any) -> str:
    if value is None:
        return ''
    if isinstance(value, str):
        return value.strip()[:7]
    if hasattr(value, 'strftime'):
        return value.strftime('%Y-%m')
    return str(value)[:7]


def _int_tolerance_equal(a: Any, b: Any, tolerance: int) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return abs(int(a) - int(b)) <= tolerance


def _field_equal(a: Any, b: Any, *, kind: str = 'text') -> bool:
    if kind == 'date':
        return _normalize_date(a) == _normalize_date(b)
    if kind == 'bool':
        return bool(a) == bool(b)
    if kind == 'int':
        return a == b
    if kind == 'float':
        if a is None and b is None:
            return True
        if a is None or b is None:
            return False
        return abs(float(a) - float(b)) < 1e-6
    return _normalize_text(a) == _normalize_text(b)


def _token_similarity(a: Any, b: Any) -> float:
    left, right = _normalize_text(a), _normalize_text(b)
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    if left == right:
        return 1.0
    if left in right or right in left:
        return 0.85
    left_tokens = set(left.split())
    right_tokens = set(right.split())
    if not left_tokens or not right_tokens:
        return 0.0
    inter = len(left_tokens & right_tokens)
    union = len(left_tokens | right_tokens)
    return inter / union if union else 0.0


@dataclass(frozen=True)
class EntityMatchConfig:
    keys: tuple[tuple[str, float, str], ...]


_SECTION_CONFIG: dict[str, EntityMatchConfig] = {
    'work_experiences': EntityMatchConfig(
        (
            ('company_name', 0.4, 'text'),
            ('position', 0.35, 'text'),
            ('start_date', 0.25, 'date'),
        )
    ),
    'educations': EntityMatchConfig(
        (
            ('institution', 0.5, 'text'),
            ('degree', 0.25, 'text'),
            ('start_date', 0.25, 'date'),
        )
    ),
    'projects': EntityMatchConfig(
        (
            ('name', 0.55, 'text'),
            ('role', 0.25, 'text'),
            ('start_date', 0.2, 'date'),
        )
    ),
    'certificates': EntityMatchConfig(
        (
            ('name', 0.6, 'text'),
            ('issuing_organization', 0.25, 'text'),
            ('issue_date', 0.15, 'date'),
        )
    ),
    'skills': EntityMatchConfig((('name', 0.7, 'text'), ('skill_type', 0.3, 'text'))),
    'languages': EntityMatchConfig(
        (('name', 0.6, 'text'), ('proficiency', 0.4, 'text'))
    ),
}

_SCALAR_CV_FIELDS: tuple[tuple[str, str], ...] = (
    ('title', 'text'),
    ('summary', 'text'),
    ('level', 'text'),
    ('total_months_of_experience', 'int'),
)

_CANDIDATE_FIELDS: tuple[tuple[str, str], ...] = (
    ('full_name', 'text'),
    ('email', 'text'),
    ('phone_number', 'text'),
    ('address', 'text'),
    ('date_of_birth', 'date'),
    ('gender', 'text'),
    ('linked_in_url', 'text'),
    ('github_url', 'text'),
    ('portfolio_url', 'text'),
)

_ENTITY_COMPARE_FIELDS: dict[str, tuple[tuple[str, str], ...]] = {
    'work_experiences': (
        ('company_name', 'text'),
        ('position', 'text'),
        ('employment_type', 'text'),
        ('location', 'text'),
        ('start_date', 'date'),
        ('end_date', 'date'),
        ('is_current', 'bool'),
        ('description', 'text'),
        ('responsibilities', 'text'),
        ('achievements', 'text'),
    ),
    'educations': (
        ('institution', 'text'),
        ('degree', 'text'),
        ('field_of_study', 'text'),
        ('start_date', 'date'),
        ('end_date', 'date'),
        ('gpa', 'float'),
        ('description', 'text'),
    ),
    'projects': (
        ('name', 'text'),
        ('role', 'text'),
        ('start_date', 'date'),
        ('end_date', 'date'),
        ('team_size', 'int'),
        ('description', 'text'),
        ('responsibilities', 'text'),
        ('achievements', 'text'),
        ('project_url', 'text'),
        ('github_url', 'text'),
    ),
    'certificates': (
        ('name', 'text'),
        ('issuing_organization', 'text'),
        ('issue_date', 'date'),
        ('expiration_date', 'date'),
        ('credential_id', 'text'),
        ('credential_url', 'text'),
        ('description', 'text'),
    ),
    'skills': (
        ('name', 'text'),
        ('skill_type', 'text'),
        ('months_of_experience', 'int'),
    ),
    'languages': (
        ('name', 'text'),
        ('proficiency', 'text'),
    ),
}


def _entity_similarity(
    left: dict[str, Any], right: dict[str, Any], config: EntityMatchConfig
) -> float:
    score = 0.0
    for key, weight, kind in config.keys:
        if kind == 'text':
            sim = _token_similarity(left.get(key), right.get(key))
        elif kind == 'date':
            sim = (
                1.0
                if _normalize_date(left.get(key)) == _normalize_date(right.get(key))
                else 0.0
            )
        else:
            sim = 1.0 if left.get(key) == right.get(key) else 0.0
        score += weight * sim
    return score


def _match_entities(
    predicted: list[dict[str, Any]],
    reference: list[dict[str, Any]],
    config: EntityMatchConfig,
) -> list[tuple[int, int, float]]:
    pairs: list[tuple[int, int, float]] = []
    for i, pred in enumerate(predicted):
        for j, ref in enumerate(reference):
            sim = _entity_similarity(pred, ref, config)
            if sim >= ENTITY_MATCH_THRESHOLD:
                pairs.append((i, j, sim))
    pairs.sort(key=lambda item: item[2], reverse=True)
    used_pred: set[int] = set()
    used_ref: set[int] = set()
    matched: list[tuple[int, int, float]] = []
    for i, j, sim in pairs:
        if i in used_pred or j in used_ref:
            continue
        used_pred.add(i)
        used_ref.add(j)
        matched.append((i, j, sim))
    return matched


def _prf(gt_count: int, pred_count: int, matched_count: int) -> dict[str, float | None]:
    if gt_count == 0 and pred_count == 0:
        return {
            'precision': 1.0,
            'recall': 1.0,
            'f1': 1.0,
            'ground_truth_count': 0,
            'predicted_count': 0,
            'matched_count': 0,
        }
    precision = matched_count / pred_count if pred_count else None
    recall = matched_count / gt_count if gt_count else None
    if precision is None or recall is None:
        f1 = None
    elif precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return {
        'precision': round(precision, 4) if precision is not None else None,
        'recall': round(recall, 4) if recall is not None else None,
        'f1': round(f1, 4) if f1 is not None else None,
        'ground_truth_count': gt_count,
        'predicted_count': pred_count,
        'matched_count': matched_count,
    }


def _normalized_names(items: list[dict[str, Any]], key: str = 'name') -> set[str]:
    return {
        n
        for n in (_normalize_text(item.get(key)) for item in items)
        if n
    }


def _set_list_metrics(
    pred_list: list[dict[str, Any]],
    ref_list: list[dict[str, Any]],
    *,
    name_key: str = 'name',
) -> dict[str, Any]:
    pred_set = _normalized_names(pred_list, name_key)
    ref_set = _normalized_names(ref_list, name_key)
    matched = pred_set & ref_set
    prf = _prf(len(ref_set), len(pred_set), len(matched))
    spurious = sorted(pred_set - ref_set)
    missed = sorted(ref_set - pred_set)
    spurious_rate = (
        len(spurious) / len(pred_set) if pred_set else None
    )
    return {
        **prf,
        'spurious_items': spurious,
        'missed_items': missed,
        'spurious_rate': round(spurious_rate, 4) if spurious_rate is not None else None,
    }


def _work_entity_field_stats(
    pred_list: list[dict[str, Any]],
    ref_list: list[dict[str, Any]],
    matches: list[tuple[int, int, float]],
) -> list[dict[str, Any]]:
    """Per work field: compared/matched across aligned pairs + missed entities."""
    stats: list[dict[str, Any]] = []
    for fname, label, kind in WORK_ENTITY_FIELDS:
        fid = field_id('work_experiences', fname)
        compared = 0
        matched = 0
        for pred_idx, ref_idx, _ in matches:
            compared += 1
            pred_item = pred_list[pred_idx]
            ref_item = ref_list[ref_idx]
            if _field_equal(pred_item.get(fname), ref_item.get(fname), kind=kind):  # type: ignore[arg-type]
                matched += 1
        missed_entities = len(ref_list) - len({m[1] for m in matches})
        extra_entities = len(pred_list) - len({m[0] for m in matches})
        stats.append(
            {
                'field_id': fid,
                'label': label,
                'metric_type': kind,
                'pair_field_accuracy': round(matched / compared, 4) if compared else None,
                'pairs_compared': compared,
                'pairs_matched': matched,
                'missed_entities': missed_entities,
                'extra_entities': extra_entities,
            }
        )
    return stats


def _scalar_group_rows(
    baseline: dict[str, Any],
    reference: dict[str, Any],
    specs: tuple[tuple[str, str, str, str, int | None], ...],
    *,
    months_tolerance: int,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for section, key, label, kind, tol in specs:
        if section == 'cv':
            pred, ref = baseline.get(key), reference.get(key)
        else:
            pred = (baseline.get(section) or {}).get(key)
            ref = (reference.get(section) or {}).get(key)
        fid = field_id(section, key)
        row: dict[str, Any] = {
            'field_id': fid,
            'label': label,
            'predicted': pred,
            'reference': ref,
        }
        if kind == 'int_tolerance':
            row['metric_type'] = 'int_tolerance'
            row['tolerance'] = tol or months_tolerance
            row['exact_match'] = _field_equal(pred, ref, kind='int')
            row['tolerance_match'] = _int_tolerance_equal(
                pred, ref, tol or months_tolerance
            )
            row['match'] = row['tolerance_match']
            if pred is not None and ref is not None:
                row['absolute_error'] = abs(int(pred) - int(ref))
        else:
            metric_kind = 'date' if kind == 'date' else 'exact'
            row['metric_type'] = metric_kind
            row['match'] = _field_equal(pred, ref, kind=metric_kind)
            row['exact_match'] = row['match']
        rows.append(row)
    return rows


def compare_extraction_baseline(
    baseline: dict[str, Any],
    current: CvDetailDTO,
    *,
    months_tolerance: int = DEFAULT_MONTHS_TOLERANCE,
) -> dict[str, Any]:
    """baseline = AI output at extract; current = profile after human correction."""
    reference = build_extraction_baseline(current)
    field_results: list[dict[str, Any]] = []

    for key, kind in _SCALAR_CV_FIELDS:
        if key == 'total_months_of_experience':
            equal = _int_tolerance_equal(
                baseline.get(key),
                reference.get(key),
                months_tolerance,
            )
        else:
            equal = _field_equal(baseline.get(key), reference.get(key), kind=kind)
        field_results.append(
            {
                'section': 'cv',
                'field': key,
                'predicted': baseline.get(key),
                'reference': reference.get(key),
                'match': equal,
            }
        )

    base_cand = baseline.get('candidate') or {}
    ref_cand = reference.get('candidate') or {}
    for key, kind in _CANDIDATE_FIELDS:
        equal = _field_equal(base_cand.get(key), ref_cand.get(key), kind=kind)
        field_results.append(
            {
                'section': 'candidate',
                'field': key,
                'predicted': base_cand.get(key),
                'reference': ref_cand.get(key),
                'match': equal,
            }
        )

    section_metrics: dict[str, Any] = {}
    matched_field_total = 0
    matched_field_count = sum(1 for row in field_results if row['match'])
    matched_field_total += len(field_results)

    for section, config in _SECTION_CONFIG.items():
        pred_list = list(baseline.get(section) or [])
        ref_list = list(reference.get(section) or [])
        matches = _match_entities(pred_list, ref_list, config)
        compare_fields = _ENTITY_COMPARE_FIELDS[section]
        pair_details: list[dict[str, Any]] = []
        for pred_idx, ref_idx, sim in matches:
            pred_item = pred_list[pred_idx]
            ref_item = ref_list[ref_idx]
            item_fields: list[dict[str, Any]] = []
            for fname, fkind in compare_fields:
                ok = _field_equal(
                    pred_item.get(fname), ref_item.get(fname), kind=fkind
                )
                item_fields.append({'field': fname, 'match': ok})
                matched_field_total += 1
                if ok:
                    matched_field_count += 1
            pair_details.append(
                {
                    'predicted_index': pred_idx,
                    'reference_index': ref_idx,
                    'similarity': round(sim, 4),
                    'fields': item_fields,
                }
            )
        section_metrics[section] = {
            **_prf(len(ref_list), len(pred_list), len(matches)),
            'pairs': pair_details,
            'unmatched_predicted_indices': sorted(
                set(range(len(pred_list))) - {m[0] for m in matches}
            ),
            'unmatched_reference_indices': sorted(
                set(range(len(ref_list))) - {m[1] for m in matches}
            ),
        }

    scalar_accuracy = (
        matched_field_count / matched_field_total if matched_field_total else None
    )
    entity_f1_values = [
        m['f1']
        for m in section_metrics.values()
        if m.get('f1') is not None
    ]
    macro_entity_f1 = (
        sum(entity_f1_values) / len(entity_f1_values) if entity_f1_values else None
    )

    work_matches = _match_entities(
        list(baseline.get('work_experiences') or []),
        list(reference.get('work_experiences') or []),
        _SECTION_CONFIG['work_experiences'],
    )
    identity_rows = _scalar_group_rows(
        baseline, reference, IDENTITY_CONTACT, months_tolerance=months_tolerance
    )
    experience_rows = _scalar_group_rows(
        baseline, reference, EXPERIENCE_TIME, months_tolerance=months_tolerance
    )
    work_field_stats = _work_entity_field_stats(
        list(baseline.get('work_experiences') or []),
        list(reference.get('work_experiences') or []),
        work_matches,
    )
    _list_name_keys = {
        'skills': 'name',
        'projects': 'name',
        'certificates': 'name',
        'educations': 'institution',
        'languages': 'name',
    }
    list_set_metrics = {
        section: _set_list_metrics(
            list(baseline.get(section) or []),
            list(reference.get(section) or []),
            name_key=_list_name_keys.get(section, 'name'),
        )
        for section, _ in LIST_SECTIONS
    }

    return {
        'baseline_version': baseline.get('version'),
        'baseline_recorded_at': baseline.get('recorded_at'),
        'months_tolerance': months_tolerance,
        'field_groups': {
            'identity_contact': {
                'label': FIELD_GROUP_LABELS['identity_contact'],
                'fields': identity_rows,
            },
            'experience_time': {
                'label': FIELD_GROUP_LABELS['experience_time'],
                'fields': experience_rows,
                'work_experiences': {
                    'entity': section_metrics.get('work_experiences'),
                    'field_stats': work_field_stats,
                },
            },
            'skills_education_cert_lang': {
                'label': FIELD_GROUP_LABELS['skills_education_cert_lang'],
                'list_set_metrics': {
                    section: {
                        'label': label,
                        **list_set_metrics[section],
                        'entity_metrics': section_metrics.get(section),
                    }
                    for section, label in LIST_SECTIONS
                },
            },
        },
        'overall': {
            'field_accuracy': round(scalar_accuracy, 4)
            if scalar_accuracy is not None
            else None,
            'macro_entity_f1': round(macro_entity_f1, 4)
            if macro_entity_f1 is not None
            else None,
            'fields_compared': matched_field_total,
            'fields_matched': matched_field_count,
        },
        'scalar_fields': field_results,
        'sections': section_metrics,
    }


def _aggregate_scalar_fields(
    eligible: list[dict[str, Any]], group_key: str
) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, Any]] = {}
    for report in eligible:
        cv_id = report.get('cv_id')
        group = (report.get('field_groups') or {}).get(group_key) or {}
        for row in group.get('fields') or []:
            fid = row['field_id']
            bucket = buckets.setdefault(
                fid,
                {
                    'field_id': fid,
                    'label': row['label'],
                    'metric_type': row.get('metric_type'),
                    'compared': 0,
                    'matched': 0,
                    'exact_matched': 0,
                    'tolerance_matched': 0,
                    'mean_absolute_error': None,
                    '_abs_errors': [],
                    'per_cv': [],
                },
            )
            both_empty = row.get('predicted') in (None, '') and row.get('reference') in (
                None,
                '',
            )
            if both_empty:
                continue
            bucket['compared'] += 1
            if row.get('match'):
                bucket['matched'] += 1
            if row.get('exact_match'):
                bucket['exact_matched'] += 1
            if row.get('tolerance_match'):
                bucket['tolerance_matched'] += 1
            if row.get('absolute_error') is not None:
                bucket['_abs_errors'].append(row['absolute_error'])
            bucket['per_cv'].append(
                {
                    'cv_id': cv_id,
                    'predicted': row.get('predicted'),
                    'reference': row.get('reference'),
                    'match': row.get('match'),
                    'exact_match': row.get('exact_match'),
                    'tolerance_match': row.get('tolerance_match'),
                    'absolute_error': row.get('absolute_error'),
                }
            )
    out: list[dict[str, Any]] = []
    for bucket in buckets.values():
        c = bucket['compared']
        errors = bucket.pop('_abs_errors')
        bucket['accuracy'] = round(bucket['matched'] / c, 4) if c else None
        bucket['exact_match_rate'] = round(bucket['exact_matched'] / c, 4) if c else None
        if bucket['metric_type'] == 'int_tolerance':
            bucket['tolerance_match_rate'] = (
                round(bucket['tolerance_matched'] / c, 4) if c else None
            )
        if errors:
            bucket['mean_absolute_error'] = round(sum(errors) / len(errors), 4)
        out.append(bucket)
    out.sort(key=lambda x: x['field_id'])
    return out


def _aggregate_work_fields(eligible: list[dict[str, Any]]) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, Any]] = {}
    for report in eligible:
        cv_id = report.get('cv_id')
        work = (
            (report.get('field_groups') or {})
            .get('experience_time', {})
            .get('work_experiences', {})
        )
        for row in work.get('field_stats') or []:
            fid = row['field_id']
            bucket = buckets.setdefault(
                fid,
                {
                    'field_id': fid,
                    'label': row['label'],
                    'metric_type': row['metric_type'],
                    'pairs_compared': 0,
                    'pairs_matched': 0,
                    'missed_entities': 0,
                    'extra_entities': 0,
                    'per_cv': [],
                },
            )
            bucket['pairs_compared'] += row.get('pairs_compared') or 0
            bucket['pairs_matched'] += row.get('pairs_matched') or 0
            bucket['missed_entities'] += row.get('missed_entities') or 0
            bucket['extra_entities'] += row.get('extra_entities') or 0
            bucket['per_cv'].append({'cv_id': cv_id, **row})
    out: list[dict[str, Any]] = []
    for bucket in buckets.values():
        pc = bucket['pairs_compared']
        bucket['pair_field_accuracy'] = round(bucket['pairs_matched'] / pc, 4) if pc else None
        out.append(bucket)
    out.sort(key=lambda x: x['field_id'])
    return out


def _aggregate_list_sections(eligible: list[dict[str, Any]]) -> dict[str, Any]:
    sections: dict[str, dict[str, Any]] = {}
    for section, label in LIST_SECTIONS:
        sec_bucket = sections.setdefault(
            section,
            {
                'label': label,
                'cv_count': 0,
                'precision_sum': 0.0,
                'recall_sum': 0.0,
                'f1_sum': 0.0,
                'spurious_rate_sum': 0.0,
                'metric_count': 0,
                'per_cv': [],
            },
        )
        for report in eligible:
            cv_id = report.get('cv_id')
            block = (
                (report.get('field_groups') or {})
                .get('skills_education_cert_lang', {})
                .get('list_set_metrics', {})
                .get(section)
            )
            if not block:
                continue
            sec_bucket['cv_count'] += 1
            for key in ('precision', 'recall', 'f1', 'spurious_rate'):
                val = block.get(key)
                if val is not None:
                    sec_bucket[f'{key}_sum'] += val
            sec_bucket['metric_count'] += 1
            sec_bucket['per_cv'].append(
                {
                    'cv_id': cv_id,
                    'precision': block.get('precision'),
                    'recall': block.get('recall'),
                    'f1': block.get('f1'),
                    'spurious_rate': block.get('spurious_rate'),
                    'spurious_items': block.get('spurious_items'),
                    'missed_items': block.get('missed_items'),
                    'ground_truth_count': block.get('ground_truth_count'),
                    'predicted_count': block.get('predicted_count'),
                    'matched_count': block.get('matched_count'),
                }
            )
    for sec in sections.values():
        n = sec['metric_count'] or sec['cv_count'] or 1
        sec['mean_precision'] = round(sec['precision_sum'] / n, 4)
        sec['mean_recall'] = round(sec['recall_sum'] / n, 4)
        sec['mean_f1'] = round(sec['f1_sum'] / n, 4)
        sec['mean_spurious_rate'] = round(sec['spurious_rate_sum'] / n, 4)
        for k in ('precision_sum', 'recall_sum', 'f1_sum', 'spurious_rate_sum', 'metric_count'):
            sec.pop(k, None)
    return sections


def build_extraction_accuracy_dashboard(
    reports: list[dict[str, Any]],
    *,
    months_tolerance: int = DEFAULT_MONTHS_TOLERANCE,
) -> dict[str, Any]:
    """Session-level aggregates for charts: per-field, per-group, per-CV."""
    eligible = [r for r in reports if r.get('has_baseline') and r.get('overall')]
    base = aggregate_accuracy_reports(reports)
    if not eligible:
        return {
            **base,
            'months_tolerance': months_tolerance,
            'dashboard': None,
        }
    per_cv_chart = [
        {
            'cv_id': r.get('cv_id'),
            'field_accuracy': (r.get('overall') or {}).get('field_accuracy'),
            'macro_entity_f1': (r.get('overall') or {}).get('macro_entity_f1'),
            'identity_contact_accuracy': _group_scalar_accuracy(
                r, 'identity_contact'
            ),
            'experience_time_accuracy': _group_scalar_accuracy(
                r, 'experience_time'
            ),
        }
        for r in eligible
    ]
    return {
        **base,
        'months_tolerance': months_tolerance,
        'dashboard': {
            'group_labels': FIELD_GROUP_LABELS,
            'identity_contact': {
                'fields': _aggregate_scalar_fields(eligible, 'identity_contact'),
            },
            'experience_time': {
                'fields': _aggregate_scalar_fields(eligible, 'experience_time'),
                'work_fields': _aggregate_work_fields(eligible),
                'work_entity_f1': _mean_section_f1(eligible, 'work_experiences'),
            },
            'skills_education_cert_lang': {
                'lists': _aggregate_list_sections(eligible),
            },
            'per_cv_summary': per_cv_chart,
            'per_cv_detail': eligible,
        },
    }


def _group_scalar_accuracy(report: dict[str, Any], group_key: str) -> float | None:
    rows = (
        (report.get('field_groups') or {}).get(group_key, {}).get('fields') or []
    )
    compared = [r for r in rows if not (
        r.get('predicted') in (None, '') and r.get('reference') in (None, '')
    )]
    if not compared:
        return None
    matched = sum(1 for r in compared if r.get('match'))
    return round(matched / len(compared), 4)


def _mean_section_f1(reports: list[dict[str, Any]], section: str) -> float | None:
    vals = [
        (r.get('sections') or {}).get(section, {}).get('f1')
        for r in reports
        if (r.get('sections') or {}).get(section, {}).get('f1') is not None
    ]
    if not vals:
        return None
    return round(sum(vals) / len(vals), 4)


def aggregate_accuracy_reports(reports: list[dict[str, Any]]) -> dict[str, Any]:
    eligible = [r for r in reports if r.get('overall')]
    if not eligible:
        return {
            'cv_count': len(reports),
            'evaluated_count': 0,
            'with_baseline': sum(1 for r in reports if r.get('has_baseline')),
            'overall': None,
        }
    field_acc = [
        r['overall']['field_accuracy']
        for r in eligible
        if r['overall'].get('field_accuracy') is not None
    ]
    macro_f1 = [
        r['overall']['macro_entity_f1']
        for r in eligible
        if r['overall'].get('macro_entity_f1') is not None
    ]
    return {
        'cv_count': len(reports),
        'evaluated_count': len(eligible),
        'with_baseline': sum(1 for r in reports if r.get('has_baseline')),
        'overall': {
            'mean_field_accuracy': round(sum(field_acc) / len(field_acc), 4)
            if field_acc
            else None,
            'mean_macro_entity_f1': round(sum(macro_f1) / len(macro_f1), 4)
            if macro_f1
            else None,
        },
        'per_cv': reports,
    }