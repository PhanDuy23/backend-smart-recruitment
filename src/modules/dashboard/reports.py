"""HR KPI report queries (Activity-based & Outcome-based) by month and HR."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlactive import DBConnection
from sqlalchemy import and_, func, literal, or_, select, text

from modules.cv.domain.enums import CvStatus
from modules.cv.infrastructure.persistence.models.tables.candidate import (
    CandidateModel,
)
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.email_cv.models import CandidateEmail, GmailCvImport
from modules.offers.models import OfferModel
from modules.recruitment_sessions.models import RecruitmentSessionModel
from modules.users.domain.enums import Role
from modules.users.infrastructure.persistence.models.orm import UserModel

_MONTH_RE = re.compile(r'^(\d{4})-(0[1-9]|1[0-2])$')
_TZ = ZoneInfo('Asia/Ho_Chi_Minh')


def month_window(
    month: str | None,
    now: datetime,
) -> tuple[str, datetime, datetime]:
    """Return (YYYY-MM, start_utc_aware, end_utc_aware) in Asia/Ho_Chi_Minh."""
    if month is None or not month.strip():
        local_now = now.astimezone(_TZ)
        year, mon = local_now.year, local_now.month
    else:
        matched = _MONTH_RE.match(month.strip())
        if not matched:
            raise ValueError('Tham số month phải có định dạng YYYY-MM.')
        year, mon = int(matched.group(1)), int(matched.group(2))

    start_local = datetime(year, mon, 1, 0, 0, 0, tzinfo=_TZ)
    if mon == 12:
        end_local = datetime(year + 1, 1, 1, 0, 0, 0, tzinfo=_TZ)
    else:
        end_local = datetime(year, mon + 1, 1, 0, 0, 0, tzinfo=_TZ)

    return f'{year:04d}-{mon:02d}', start_local.astimezone(UTC), end_local.astimezone(UTC)


def _empty_metrics() -> dict[str, dict[str, int]]:
    return {
        'activity': {
            'cv_screened': 0,
            'candidates_contacted': 0,
            'interviews_scheduled': 0,
            'interviews_evaluated': 0,
        },
        'outcome': {
            'interview_passed': 0,
            'offers_sent': 0,
            'offers_accepted': 0,
            'hired': 0,
        },
    }


def _compute_rates(metrics: dict[str, dict[str, int]]) -> dict[str, float | None]:
    evaluated = metrics['activity']['interviews_evaluated']
    passed = metrics['outcome']['interview_passed']
    offers_sent = metrics['outcome']['offers_sent']
    offers_accepted = metrics['outcome']['offers_accepted']
    return {
        'interview_pass_rate': (
            round((passed / evaluated) * 100, 1) if evaluated > 0 else None
        ),
        'offer_accept_rate': (
            round((offers_accepted / offers_sent) * 100, 1)
            if offers_sent > 0
            else None
        ),
    }


async def _has_pi_event_table(db) -> bool:
    if db.bind is None or db.bind.dialect.name != 'postgresql':
        return False
    res = await db.execute(
        text("SELECT to_regclass('pi.event') IS NOT NULL")
    )
    return bool(res.scalar_one_or_none())


def _add_pair(
    bucket: dict[UUID | None, set[str]],
    hr_id: UUID | None,
    entity_key: str,
) -> None:
    bucket.setdefault(hr_id, set()).add(entity_key)


async def _query_pi_status_pairs(
    db,
    *,
    activity: str,
    after_values: tuple[str, ...],
    start_utc: datetime,
    end_utc: datetime,
    hr_id: UUID | None,
) -> list[tuple[UUID | None, UUID]]:
    hr_clause = 'AND s.assigned_hr_id = :hr_id' if hr_id is not None else ''
    sql = text(
        f"""
        SELECT s.assigned_hr_id, e.cv_id
        FROM pi.event e
        JOIN cvs c ON c.id = e.cv_id
        JOIN candidates p ON p.id = c.candidate_id
        JOIN recruitment_sessions s ON s.id = COALESCE(e.session_id, c.recruitment_session_id)
        WHERE e.activity = :activity
          AND e.facts->>'after' = ANY(:after_values)
          AND e.occurred_at >= :start_utc
          AND e.occurred_at < :end_utc
          AND c.deleted_at IS NULL
          AND p.deleted_at IS NULL
          {hr_clause}
        """
    )
    params: dict = {
        'activity': activity,
        'after_values': list(after_values),
        'start_utc': start_utc,
        'end_utc': end_utc,
    }
    if hr_id is not None:
        params['hr_id'] = hr_id
    return (await db.execute(sql, params)).all()


async def _query_pi_schedule_pairs(
    db,
    *,
    start_utc: datetime,
    end_utc: datetime,
    hr_id: UUID | None,
) -> list[tuple[UUID | None, UUID]]:
    hr_clause = 'AND s.assigned_hr_id = :hr_id' if hr_id is not None else ''
    sql = text(
        f"""
        SELECT s.assigned_hr_id, e.cv_id
        FROM pi.event e
        JOIN cvs c ON c.id = e.cv_id
        JOIN candidates p ON p.id = c.candidate_id
        JOIN recruitment_sessions s ON s.id = COALESCE(e.session_id, c.recruitment_session_id)
        WHERE e.activity IN ('interview.schedule_set', 'interview.schedule_edited')
          AND e.occurred_at >= :start_utc
          AND e.occurred_at < :end_utc
          AND c.deleted_at IS NULL
          AND p.deleted_at IS NULL
          {hr_clause}
        """
    )
    params: dict = {'start_utc': start_utc, 'end_utc': end_utc}
    if hr_id is not None:
        params['hr_id'] = hr_id
    return (await db.execute(sql, params)).all()


async def _query_legacy_cv_status_pairs(
    db,
    *,
    statuses: tuple[CvStatus, ...],
    start_naive: datetime,
    end_naive: datetime,
    hr_id: UUID | None,
    has_pi: bool,
    pi_after_values: tuple[str, ...] = (),
) -> list[tuple[UUID | None, UUID]]:
    stmt = (
        select(RecruitmentSessionModel.assigned_hr_id, CvModel.id)
        .join(CandidateModel, CandidateModel.id == CvModel.candidate_id)
        .join(
            RecruitmentSessionModel,
            RecruitmentSessionModel.id == CvModel.recruitment_session_id,
        )
        .where(
            CvModel.deleted_at.is_(None),
            CandidateModel.deleted_at.is_(None),
            CvModel.status.in_(statuses),
            CvModel.updated_at >= start_naive,
            CvModel.updated_at < end_naive,
        )
    )
    if hr_id is not None:
        stmt = stmt.where(RecruitmentSessionModel.assigned_hr_id == hr_id)
    if has_pi and pi_after_values:
        stmt = stmt.where(
            text(
                "NOT EXISTS (SELECT 1 FROM pi.event e WHERE e.cv_id = cvs.id "
                "AND e.activity = 'application.status' "
                "AND e.facts->>'after' = ANY(:pi_after))"
            ).bindparams(pi_after=list(pi_after_values))
        )
    return (await db.execute(stmt)).all()


async def hr_kpi_report(
    conn: DBConnection,
    *,
    month: str | None = None,
    hr_id: UUID | None = None,
    now: datetime | None = None,
) -> dict:
    """Compute Activity-based & Outcome-based KPIs for all HRs or one HR."""
    current_now = now or datetime.now(UTC)
    month_label, start_utc, end_utc = month_window(month, current_now)
    start_naive = start_utc.replace(tzinfo=None)
    end_naive = end_utc.replace(tzinfo=None)

    sets: dict[str, dict[UUID | None, set[str]]] = {
        'cv_screened': {},
        'candidates_contacted': {},
        'interviews_scheduled': {},
        'interviews_evaluated': {},
        'interview_passed': {},
        'offers_sent': {},
        'offers_accepted': {},
        'hired': {},
    }

    async with conn.async_sessionmaker() as db:
        has_pi = await _has_pi_event_table(db)

        # HR dropdown options: all active HR users + any HR assigned to sessions
        hr_rows = (
            await db.execute(
                select(
                    UserModel.id,
                    UserModel.fullname,
                    UserModel.email,
                    UserModel.is_active,
                )
                .where(
                    UserModel.deleted_at.is_(None),
                    or_(
                        UserModel.role == Role.HR,
                        UserModel.id.in_(
                            select(RecruitmentSessionModel.assigned_hr_id).where(
                                RecruitmentSessionModel.assigned_hr_id.isnot(None)
                            )
                        ),
                    ),
                )
                .order_by(UserModel.fullname.asc())
            )
        ).all()

        # 1. KPI: Số CV đã sàng lọc
        if has_pi:
            for row_hr, cv_id in await _query_pi_status_pairs(
                db,
                activity='application.status',
                after_values=(CvStatus.CV_PASSED.value, CvStatus.CV_FAILED.value),
                start_utc=start_utc,
                end_utc=end_utc,
                hr_id=hr_id,
            ):
                _add_pair(sets['cv_screened'], row_hr, str(cv_id))

        for row_hr, cv_id in await _query_legacy_cv_status_pairs(
            db,
            statuses=(
                CvStatus.CV_PASSED,
                CvStatus.CV_FAILED,
                CvStatus.INTERVIEW_PASSED,
                CvStatus.INTERVIEW_FAILED,
                CvStatus.HIRED,
            ),
            start_naive=start_naive,
            end_naive=end_naive,
            hr_id=hr_id,
            has_pi=has_pi,
            pi_after_values=(CvStatus.CV_PASSED.value, CvStatus.CV_FAILED.value),
        ):
            _add_pair(sets['cv_screened'], row_hr, str(cv_id))

        # Intake-level screening records (if used)
        intake_hr_col = func.coalesce(
            GmailCvImport.screened_by, RecruitmentSessionModel.assigned_hr_id
        )
        intake_stmt = (
            select(intake_hr_col, GmailCvImport.cv_id)
            .join(CvModel, CvModel.id == GmailCvImport.cv_id)
            .join(CandidateModel, CandidateModel.id == CvModel.candidate_id)
            .outerjoin(
                RecruitmentSessionModel,
                RecruitmentSessionModel.id == GmailCvImport.recruitment_session_id,
            )
            .where(
                CvModel.deleted_at.is_(None),
                CandidateModel.deleted_at.is_(None),
                GmailCvImport.screening_result.in_(('PASSED', 'REJECTED')),
                GmailCvImport.screened_at.isnot(None),
                GmailCvImport.screened_at >= start_utc,
                GmailCvImport.screened_at < end_utc,
            )
        )
        if hr_id is not None:
            intake_stmt = intake_stmt.where(intake_hr_col == hr_id)
        for row_hr, cv_id in (await db.execute(intake_stmt)).all():
            _add_pair(sets['cv_screened'], row_hr, str(cv_id))

        # 2. KPI: Số ứng viên đã liên hệ (CandidateEmail SENT)
        contact_hr_col = func.coalesce(
            CandidateEmail.requested_by, RecruitmentSessionModel.assigned_hr_id
        )
        contact_stmt = (
            select(
                contact_hr_col,
                CandidateEmail.cv_id,
                CandidateEmail.import_id,
                CandidateEmail.id,
            )
            .join(
                RecruitmentSessionModel,
                RecruitmentSessionModel.id == CandidateEmail.session_id,
            )
            .outerjoin(CvModel, CvModel.id == CandidateEmail.cv_id)
            .outerjoin(CandidateModel, CandidateModel.id == CvModel.candidate_id)
            .where(
                CandidateEmail.status == 'SENT',
                CandidateEmail.sent_at.isnot(None),
                CandidateEmail.sent_at >= start_utc,
                CandidateEmail.sent_at < end_utc,
                or_(
                    CandidateEmail.cv_id.is_(None),
                    and_(
                        CvModel.deleted_at.is_(None),
                        CandidateModel.deleted_at.is_(None),
                    ),
                ),
            )
        )
        if hr_id is not None:
            contact_stmt = contact_stmt.where(contact_hr_col == hr_id)
        for row_hr, cv_id, import_id, email_id in (await db.execute(contact_stmt)).all():
            key = str(cv_id) if cv_id is not None else (import_id or str(email_id))
            _add_pair(sets['candidates_contacted'], row_hr, key)

        # 3. KPI: Số lịch phỏng vấn đã điều phối
        if has_pi:
            for row_hr, cv_id in await _query_pi_schedule_pairs(
                db,
                start_utc=start_utc,
                end_utc=end_utc,
                hr_id=hr_id,
            ):
                _add_pair(sets['interviews_scheduled'], row_hr, str(cv_id))

        sched_stmt = (
            select(RecruitmentSessionModel.assigned_hr_id, CvModel.id)
            .join(CandidateModel, CandidateModel.id == CvModel.candidate_id)
            .join(
                RecruitmentSessionModel,
                RecruitmentSessionModel.id == CvModel.recruitment_session_id,
            )
            .where(
                CvModel.deleted_at.is_(None),
                CandidateModel.deleted_at.is_(None),
                CvModel.interview_schedule.isnot(None),
                func.trim(CvModel.interview_schedule) != literal(''),
                CvModel.updated_at >= start_naive,
                CvModel.updated_at < end_naive,
            )
        )
        if hr_id is not None:
            sched_stmt = sched_stmt.where(RecruitmentSessionModel.assigned_hr_id == hr_id)
        if has_pi:
            sched_stmt = sched_stmt.where(
                text(
                    "NOT EXISTS (SELECT 1 FROM pi.event e WHERE e.cv_id = cvs.id "
                    "AND e.activity IN ('interview.schedule_set', 'interview.schedule_edited'))"
                )
            )
        for row_hr, cv_id in (await db.execute(sched_stmt)).all():
            _add_pair(sets['interviews_scheduled'], row_hr, str(cv_id))

        # 4. KPI: Số đánh giá phỏng vấn đã hoàn thành (INTERVIEW_PASSED / INTERVIEW_FAILED)
        if has_pi:
            for row_hr, cv_id in await _query_pi_status_pairs(
                db,
                activity='application.status',
                after_values=(
                    CvStatus.INTERVIEW_PASSED.value,
                    CvStatus.INTERVIEW_FAILED.value,
                ),
                start_utc=start_utc,
                end_utc=end_utc,
                hr_id=hr_id,
            ):
                _add_pair(sets['interviews_evaluated'], row_hr, str(cv_id))

        for row_hr, cv_id in await _query_legacy_cv_status_pairs(
            db,
            statuses=(
                CvStatus.INTERVIEW_PASSED,
                CvStatus.INTERVIEW_FAILED,
                CvStatus.HIRED,
            ),
            start_naive=start_naive,
            end_naive=end_naive,
            hr_id=hr_id,
            has_pi=has_pi,
            pi_after_values=(
                CvStatus.INTERVIEW_PASSED.value,
                CvStatus.INTERVIEW_FAILED.value,
            ),
        ):
            _add_pair(sets['interviews_evaluated'], row_hr, str(cv_id))

        # 5. KPI: Số ứng viên đạt vòng phỏng vấn
        if has_pi:
            for row_hr, cv_id in await _query_pi_status_pairs(
                db,
                activity='application.status',
                after_values=(CvStatus.INTERVIEW_PASSED.value,),
                start_utc=start_utc,
                end_utc=end_utc,
                hr_id=hr_id,
            ):
                _add_pair(sets['interview_passed'], row_hr, str(cv_id))

        for row_hr, cv_id in await _query_legacy_cv_status_pairs(
            db,
            statuses=(CvStatus.INTERVIEW_PASSED, CvStatus.HIRED),
            start_naive=start_naive,
            end_naive=end_naive,
            hr_id=hr_id,
            has_pi=has_pi,
            pi_after_values=(CvStatus.INTERVIEW_PASSED.value,),
        ):
            _add_pair(sets['interview_passed'], row_hr, str(cv_id))

        # 6 & 7. KPI: Offer (nhận Offer = OFFER_SENT; chấp nhận Offer = ACCEPTED)
        if has_pi:
            for row_hr, cv_id in await _query_pi_status_pairs(
                db,
                activity='offer.status',
                after_values=('OFFER_SENT',),
                start_utc=start_utc,
                end_utc=end_utc,
                hr_id=hr_id,
            ):
                _add_pair(sets['offers_sent'], row_hr, str(cv_id))

            for row_hr, cv_id in await _query_pi_status_pairs(
                db,
                activity='offer.status',
                after_values=('ACCEPTED',),
                start_utc=start_utc,
                end_utc=end_utc,
                hr_id=hr_id,
            ):
                _add_pair(sets['offers_accepted'], row_hr, str(cv_id))

        for metric_key, offer_statuses, pi_after in (
            ('offers_sent', ('OFFER_SENT', 'ACCEPTED', 'REJECTED'), 'OFFER_SENT'),
            ('offers_accepted', ('ACCEPTED',), 'ACCEPTED'),
        ):
            offer_stmt = (
                select(RecruitmentSessionModel.assigned_hr_id, OfferModel.cv_id)
                .join(CvModel, CvModel.id == OfferModel.cv_id)
                .join(CandidateModel, CandidateModel.id == CvModel.candidate_id)
                .join(
                    RecruitmentSessionModel,
                    RecruitmentSessionModel.id == OfferModel.recruitment_session_id,
                )
                .where(
                    CvModel.deleted_at.is_(None),
                    CandidateModel.deleted_at.is_(None),
                    OfferModel.status.in_(offer_statuses),
                    OfferModel.updated_at >= start_utc,
                    OfferModel.updated_at < end_utc,
                )
            )
            if hr_id is not None:
                offer_stmt = offer_stmt.where(
                    RecruitmentSessionModel.assigned_hr_id == hr_id
                )
            if has_pi:
                offer_stmt = offer_stmt.where(
                    text(
                        "NOT EXISTS (SELECT 1 FROM pi.event e WHERE e.cv_id = offers.cv_id "
                        "AND e.activity = 'offer.status' AND e.facts->>'after' = :pi_after)"
                    ).bindparams(pi_after=pi_after)
                )
            for row_hr, cv_id in (await db.execute(offer_stmt)).all():
                _add_pair(sets[metric_key], row_hr, str(cv_id))

        # 8. KPI: Số ứng viên chính thức được tuyển dụng (HIRED)
        if has_pi:
            for row_hr, cv_id in await _query_pi_status_pairs(
                db,
                activity='application.status',
                after_values=(CvStatus.HIRED.value,),
                start_utc=start_utc,
                end_utc=end_utc,
                hr_id=hr_id,
            ):
                _add_pair(sets['hired'], row_hr, str(cv_id))

        for row_hr, cv_id in await _query_legacy_cv_status_pairs(
            db,
            statuses=(CvStatus.HIRED,),
            start_naive=start_naive,
            end_naive=end_naive,
            hr_id=hr_id,
            has_pi=has_pi,
            pi_after_values=(CvStatus.HIRED.value,),
        ):
            _add_pair(sets['hired'], row_hr, str(cv_id))

    # Build summary (distinct across all HRs, or filtered to hr_id)
    summary = _empty_metrics()
    activity_keys = ('cv_screened', 'candidates_contacted', 'interviews_scheduled', 'interviews_evaluated')
    outcome_keys = ('interview_passed', 'offers_sent', 'offers_accepted', 'hired')

    for k in activity_keys:
        union_all = set().union(*sets[k].values()) if sets[k] else set()
        summary['activity'][k] = len(union_all)
    for k in outcome_keys:
        union_all = set().union(*sets[k].values()) if sets[k] else set()
        summary['outcome'][k] = len(union_all)

    hr_options = [
        {
            'id': str(uid),
            'fullname': fullname,
            'email': email,
            'is_active': bool(is_active),
        }
        for uid, fullname, email, is_active in hr_rows
    ]

    by_hr = []
    for uid, fullname, email, is_active in hr_rows:
        if hr_id is not None and uid != hr_id:
            continue
        row_metrics = _empty_metrics()
        for k in activity_keys:
            row_metrics['activity'][k] = len(sets[k].get(uid, set()))
        for k in outcome_keys:
            row_metrics['outcome'][k] = len(sets[k].get(uid, set()))
        by_hr.append(
            {
                'hr_id': str(uid),
                'fullname': fullname,
                'email': email,
                'is_active': bool(is_active),
                **row_metrics,
                'rates': _compute_rates(row_metrics),
            }
        )

    return {
        'generated_at': current_now,
        'month': month_label,
        'timezone': 'Asia/Ho_Chi_Minh',
        'selected_hr_id': str(hr_id) if hr_id is not None else None,
        'hr_options': hr_options,
        'summary': {
            **summary,
            'rates': _compute_rates(summary),
        },
        'by_hr': by_hr,
    }
