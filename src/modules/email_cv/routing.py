"""Route incoming attachments to a recruitment session, never by CV keywords."""

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import getaddresses
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from modules.recruitment_sessions.models import JobDescriptionModel, RecruitmentSessionModel
from modules.users.domain.enums import Role
from modules.users.infrastructure.persistence.models.orm import UserModel

CODE = re.compile(r'^[a-z0-9][a-z0-9_-]{0,39}$')
SUBJECT_CODE = re.compile(r'\[([a-zA-Z0-9][a-zA-Z0-9_-]{0,39})\]')
RECIPIENT_HEADERS = {'to', 'cc', 'delivered-to', 'x-original-to'}


@dataclass(frozen=True)
class RoutingHint:
    code: str | None
    recipients: tuple[str, ...]
    reason: str


def routing_hint(headers: list[dict], mailbox: str) -> RoutingHint:
    """Retain repeated recipient headers; conflicting codes require human review."""
    mailbox = mailbox.strip().lower()
    local, _, domain = mailbox.partition('@')
    values = [
        str(h.get('value', ''))
        for h in headers
        if str(h.get('name', '')).lower() in RECIPIENT_HEADERS
    ]
    recipients = tuple(
        sorted({address.lower() for _, address in getaddresses(values) if address})
    )
    aliases = set()
    invalid_alias = False
    for address in recipients:
        recipient_local, _, recipient_domain = address.partition('@')
        if recipient_domain == domain and recipient_local.startswith(local + '+'):
            code = recipient_local[len(local) + 1 :]
            if CODE.fullmatch(code):
                aliases.add(code)
            else:
                invalid_alias = True
    subjects = ' '.join(
        str(h.get('value', ''))
        for h in headers
        if str(h.get('name', '')).lower() == 'subject'
    )
    subject_codes = {code.lower() for code in SUBJECT_CODE.findall(subjects)}
    if invalid_alias or len(aliases) > 1 or len(subject_codes) > 1:
        return RoutingHint(None, recipients, 'AMBIGUOUS_RECIPIENT_OR_SUBJECT')
    if aliases and subject_codes and aliases != subject_codes:
        return RoutingHint(None, recipients, 'RECIPIENT_SUBJECT_CONFLICT')
    codes = aliases or subject_codes
    if not codes:
        return RoutingHint(None, recipients, 'MISSING_CODE')
    return RoutingHint(
        next(iter(codes)), recipients, 'RECIPIENT_ALIAS' if aliases else 'SUBJECT_CODE'
    )


@dataclass(frozen=True)
class IntakeRoute:
    session_id: UUID | None
    assigned_hr_id: UUID | None
    status: str
    reason: str


async def resolve_route(session: AsyncSession, hint: RoutingHint) -> IntakeRoute:
    if hint.code is None:
        return IntakeRoute(None, None, 'UNCLASSIFIED', hint.reason)
    row = (
        await session.execute(
            select(RecruitmentSessionModel, JobDescriptionModel.status)
            .join(
                JobDescriptionModel,
                JobDescriptionModel.id == RecruitmentSessionModel.jd_id,
            )
            .where(RecruitmentSessionModel.intake_code == hint.code)
            .with_for_update(of=RecruitmentSessionModel)
        )
    ).first()
    if row is None:
        return IntakeRoute(None, None, 'UNCLASSIFIED', 'UNKNOWN_CODE')
    recruitment, jd_status = row
    deadline = recruitment.application_deadline
    if deadline and deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=UTC)
    if (
        recruitment.status != 'OPEN'
        or jd_status not in ('APPROVED', 'COMPLETED')
        or (deadline and deadline <= datetime.now(UTC))
    ):
        return IntakeRoute(None, None, 'UNCLASSIFIED', 'SESSION_NOT_ACCEPTING')
    hr = (
        await session.get(UserModel, recruitment.assigned_hr_id)
        if recruitment.assigned_hr_id
        else None
    )
    if (
        hr is None
        or hr.role != Role.HR
        or not hr.is_active
        or hr.deleted_at is not None
    ):
        return IntakeRoute(recruitment.id, None, 'UNASSIGNED', 'NO_ACTIVE_HR')
    return IntakeRoute(recruitment.id, hr.id, 'PENDING_REVIEW', hint.reason)
