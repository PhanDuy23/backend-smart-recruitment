"""Đồng bộ total_months_of_experience với experience_stats từ timeline làm việc."""

from __future__ import annotations

import dataclasses
from datetime import UTC, date, datetime
from typing import Any

from modules.ai.extract.domain.cv_profile import CVProfile, Project, WorkExperience
from modules.cv.application.services.cv_enrichment import CvEnrichmentService
from uuid import UUID

from sqlactive import DBConnection
from sqlalchemy import update as sa_update

from modules.cv.domain.value_objects import ExperienceStats
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel


def timeline_total_months(stats: ExperienceStats) -> int:
    return stats.total_formal_exp_months + stats.total_internship_months


def resolve_total_months_of_experience(
    stats: ExperienceStats,
    self_reported: int | None,
) -> int | None:
    """Ưu tiên tổng tháng tính từ work_experiences; fallback số tự khai extract/HR."""
    from_timeline = timeline_total_months(stats)
    if from_timeline > 0:
        return from_timeline
    if self_reported is not None and self_reported >= 0:
        return self_reported
    return None


def experience_stats_to_dict(stats: ExperienceStats) -> dict[str, Any]:
    data = dataclasses.asdict(stats)
    data['domains'] = list(data['domains'])
    data['technical_focus'] = list(data['technical_focus'])
    return data


def _to_date(value: date | datetime | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    return value


def _adapt_work(item: Any) -> WorkExperience:
    return WorkExperience(
        company_name=getattr(item, 'company_name', None),
        position=getattr(item, 'position', None),
        employment_type=getattr(item, 'employment_type', None),
        location=getattr(item, 'location', None),
        start_date=_to_date(getattr(item, 'start_date', None)),
        end_date=_to_date(getattr(item, 'end_date', None)),
        is_current=bool(getattr(item, 'is_current', False)),
        description=getattr(item, 'description', None),
        responsibilities=getattr(item, 'responsibilities', None),
        achievements=getattr(item, 'achievements', None),
        domains=list(getattr(item, 'domains', None) or []),
        technical_focus=list(getattr(item, 'technical_focus', None) or []),
    )


def _adapt_project(item: Any) -> Project:
    return Project(
        name=getattr(item, 'name', None),
        start_date=_to_date(getattr(item, 'start_date', None)),
        end_date=_to_date(getattr(item, 'end_date', None)),
        description=getattr(item, 'description', None),
        responsibilities=getattr(item, 'responsibilities', None),
        achievements=getattr(item, 'achievements', None),
        domains=list(getattr(item, 'domains', None) or []),
        technical_focus=list(getattr(item, 'technical_focus', None) or []),
    )


def recompute_experience_stats(
    work_experiences: list[Any],
    projects: list[Any] | None = None,
    *,
    reference_date: datetime | None = None,
) -> ExperienceStats:
    enricher = CvEnrichmentService()
    ref = reference_date or datetime.now(UTC)
    profile = CVProfile(
        work_experiences=[_adapt_work(w) for w in work_experiences],
        projects=[_adapt_project(p) for p in (projects or [])],
    )
    work = enricher._enrich_work_experiences(profile, ref)
    projects_enriched = enricher._enrich_projects(
        dataclasses.replace(profile, work_experiences=work),
    )
    return enricher._calc_experience_stats(work, projects_enriched)


async def persist_experience_months_sync(
    db_conn: DBConnection,
    cv_id: UUID,
    stats: ExperienceStats,
    self_reported: int | None,
) -> int | None:
    """Ghi experience_stats + total_months_of_experience đồng bộ lên cvs."""
    total = resolve_total_months_of_experience(stats, self_reported)
    stats_dict = experience_stats_to_dict(stats)
    async with db_conn.async_sessionmaker() as session, session.begin():
        await session.execute(
            sa_update(CvModel)
            .where(CvModel.id == cv_id)
            .values(
                experience_stats=stats_dict,
                total_months_of_experience=total,
            )
        )
    return total