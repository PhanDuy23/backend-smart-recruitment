"""Snapshot CV detail at first successful extract (ground-truth comparison baseline)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import cast, literal, or_
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import ColumnElement

from modules.cv.presentation.dtos.cv_detail import CvDetailDTO

BASELINE_VERSION = 1

_JSONB_JSON_NULL = cast(literal('null'), JSONB)


def extraction_baseline_json_is_unset(column) -> ColumnElement[bool]:
    """True when no baseline snapshot (SQL NULL or JSONB json null from ORM saves)."""
    return or_(column.is_(None), column == _JSONB_JSON_NULL)


def _iso_date(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        return text[:10] if text else None
    if hasattr(value, 'strftime'):
        return value.strftime('%Y-%m-%d')
    return str(value)[:10]


def _text(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def build_extraction_baseline(dto: CvDetailDTO) -> dict[str, Any]:
    """Serialize eval-relevant fields; excludes HR-only and post-extract system fields."""
    candidate = dto.candidate
    return {
        'version': BASELINE_VERSION,
        'recorded_at': datetime.now(UTC).isoformat(),
        'title': _text(dto.title),
        'summary': _text(dto.summary),
        'level': _text(dto.level),
        'total_months_of_experience': dto.total_months_of_experience,
        'candidate': {
            'full_name': _text(candidate.full_name),
            'email': _text(candidate.email),
            'phone_number': _text(candidate.phone_number),
            'address': _text(candidate.address),
            'date_of_birth': _iso_date(candidate.date_of_birth),
            'gender': _text(candidate.gender),
            'linked_in_url': _text(candidate.linked_in_url),
            'github_url': _text(candidate.github_url),
            'portfolio_url': _text(candidate.portfolio_url),
        },
        'work_experiences': [
            {
                'company_name': _text(w.company_name),
                'position': _text(w.position),
                'employment_type': _text(w.employment_type),
                'location': _text(w.location),
                'start_date': _iso_date(w.start_date),
                'end_date': _iso_date(w.end_date),
                'is_current': w.is_current,
                'description': _text(w.description),
                'responsibilities': _text(w.responsibilities),
                'achievements': _text(w.achievements),
            }
            for w in dto.work_experiences
        ],
        'educations': [
            {
                'institution': _text(e.institution),
                'degree': _text(e.degree),
                'field_of_study': _text(e.field_of_study),
                'start_date': _iso_date(e.start_date),
                'end_date': _iso_date(e.end_date),
                'gpa': float(e.gpa) if e.gpa is not None else None,
                'gpa_scale': e.gpa_scale,
                'description': _text(e.description),
            }
            for e in dto.educations
        ],
        'projects': [
            {
                'name': _text(p.name),
                'role': _text(p.role),
                'start_date': _iso_date(p.start_date),
                'end_date': _iso_date(p.end_date),
                'team_size': p.team_size,
                'description': _text(p.description),
                'responsibilities': _text(p.responsibilities),
                'achievements': _text(p.achievements),
                'project_url': _text(p.project_url),
                'github_url': _text(p.github_url),
            }
            for p in dto.projects
        ],
        'certificates': [
            {
                'name': _text(c.name),
                'issuing_organization': _text(c.issuing_organization),
                'issue_date': _iso_date(c.issue_date),
                'expiration_date': _iso_date(c.expiration_date),
                'credential_id': _text(c.credential_id),
                'credential_url': _text(c.credential_url),
                'description': _text(c.description),
            }
            for c in dto.certificates
        ],
        'skills': [
            {
                'name': _text(s.name),
                'skill_type': _text(s.skill_type),
                'months_of_experience': s.months_of_experience,
            }
            for s in dto.skills
        ],
        'languages': [
            {
                'name': _text(lang.name),
                'proficiency': _text(lang.proficiency),
            }
            for lang in dto.languages
        ],
    }