"""Atomic extraction snapshots, isolated from interactive edit repositories."""

from dataclasses import replace
from datetime import UTC, datetime
from time import monotonic
from typing import Any
from uuid import UUID, uuid4

from simple_result import Err, Result
from sqlactive import DBConnection
from sqlalchemy import DateTime, delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import noload

from core.logger import get_app_logger
from modules.cv.application.use_cases.upsert_cv_detail import (
    UpsertCvDetailCommand,
    UpsertCvDetailHandler,
    UpsertCvDetailResult,
)
from modules.cv.domain.enums import SkillType
from modules.cv.infrastructure.persistence.repositories.candidate_repository import (
    SQLCandidateRepository,
)
from modules.cv.infrastructure.persistence.repositories.certificate_repository import (
    SQLCertificateRepository,
)
from modules.cv.infrastructure.persistence.repositories.cv_language_repository import (
    SQLCvLanguageRepository,
)
from modules.cv.infrastructure.persistence.repositories.cv_repository import (
    SQLCvRepository,
)
from modules.cv.infrastructure.persistence.repositories.cv_skill_repository import (
    SQLCvSkillRepository,
)
from modules.cv.infrastructure.persistence.repositories.education_repository import (
    SQLEducationRepository,
)
from modules.cv.infrastructure.persistence.repositories.language_repository import (
    SQLLanguageRepository,
)
from modules.cv.infrastructure.persistence.repositories.project_repository import (
    SQLProjectRepository,
)
from modules.cv.infrastructure.persistence.repositories.skill_repository import (
    SQLSkillRepository,
)
from modules.cv.infrastructure.persistence.repositories.work_experience_repository import (
    SQLWorkExperienceRepository,
)

logger = get_app_logger('cv.extraction_persistence')


class _SessionRepository:
    """Use existing entity mapping, but never ActiveRecord.save/commit/refresh."""

    def __init__(self, session, source):
        self.session, self.source = session, source
        self.model = source.model_class
        self.cache: dict[UUID, Any] = {}
        self.names: dict[str, Any] = {}
        self.removed: set[UUID] = set()

    async def query(self, *criteria):
        statement = select(self.model).options(noload('*')).where(*criteria)
        if self.model.__tablename__ in ('candidates', 'cvs'):
            statement = statement.with_for_update()
        rows = (await self.session.scalars(statement)).all()
        self.cache.update({row.id: row for row in rows})
        return rows

    async def get_by_id(self, identity):
        row = self.cache.get(identity)
        if row is None:
            rows = await self.query(self.model.id == identity)
            row = rows[0] if rows else None
        return row.to_entity() if row is not None else None

    async def get_by_email(self, email):
        rows = await self.query(self.model.email == email)
        return rows[0].to_entity() if rows else None

    async def get_by_phone(self, phone):
        rows = await self.query(self.model.phone_number == phone)
        return rows[0].to_entity() if rows else None

    async def all_by_candidate(self, identity):
        return [
            row.to_entity()
            for row in await self.query(self.model.candidate_id == identity)
        ]

    async def all_by_cv(self, identity):
        return [
            row.to_entity() for row in await self.query(self.model.cv_id == identity)
        ]

    async def create(self, entity):
        row = self.model.from_entity(entity)
        row.created_at = row.updated_at = datetime.now(UTC)
        self.normalize_dates(row)
        self.session.add(row)
        self.cache[row.id] = row
        return row.to_entity()

    async def update(self, entity):
        if await self.get_by_id(entity.id) is None:
            return None
        row = self.cache[entity.id]
        self.source._apply_update(row, entity)
        row.updated_at = datetime.now(UTC)
        self.normalize_dates(row)
        return row.to_entity()

    def normalize_dates(self, row):
        # Domain dates are epoch seconds; don't rely on commit/refresh to
        # coerce dates (the legacy education mapper assigns them directly).
        for column in self.model.__table__.columns:
            value = getattr(row, column.key)
            if not isinstance(column.type, DateTime) or value is None:
                continue
            if isinstance(value, (int, float)):
                value = datetime.fromtimestamp(value, tz=UTC)
            if isinstance(value, datetime):
                if not column.type.timezone and value.tzinfo is not None:
                    value = value.astimezone(UTC).replace(tzinfo=None)
                elif column.type.timezone and value.tzinfo is None:
                    value = value.replace(tzinfo=UTC)
                setattr(row, column.key, value)

    async def delete(self, identity):
        self.removed.add(identity)

    async def delete_by_cv(self, identity):
        await self.session.execute(
            delete(self.model).where(self.model.cv_id == identity)
        )

    async def get_or_create(self, name, **_kwargs):
        # Names were resolved in bulk, including concurrent inserts, before mapping.
        return self.names[name].to_entity()

    async def prepare_names(self, values):
        if not values:
            return
        names = sorted(values)
        existing = await self.query(self.model.name.in_(names))
        self.names = {row.name: row for row in existing}
        missing = [
            dict(id=uuid4(), name=name, **values[name])
            for name in names
            if name not in self.names
        ]
        if missing:
            dialect = self.session.bind.dialect.name
            insert = (
                pg_insert
                if dialect == 'postgresql'
                else sqlite_insert
                if dialect == 'sqlite'
                else None
            )
            if insert is None:
                raise ValueError('Extraction snapshots require PostgreSQL or SQLite.')
            # No lookup or commit per skill; unique(name) handles competing writers.
            await self.session.execute(
                insert(self.model)
                .values(missing)
                .on_conflict_do_nothing(index_elements=['name'])
            )
            self.names = {
                row.name: row for row in await self.query(self.model.name.in_(names))
            }


class ExtractedCvDetailWriter:
    """Same mapping/merge rules as the legacy handler, one snapshot transaction."""

    def __init__(self, conn: DBConnection):
        self.conn = conn

    async def handle(
        self, command: UpsertCvDetailCommand
    ) -> Result[UpsertCvDetailResult, Exception]:
        started = monotonic()
        try:
            result: Result[UpsertCvDetailResult, Exception] | None = None
            # A concurrent job may insert the same candidate contact between
            # our lookup and insert; the unique index turns that into an
            # IntegrityError. Retry once — the second attempt resolves the
            # existing candidate by email/phone and merges into it.
            for attempt in (1, 2):
                try:
                    result = await self._attempt(command, started)
                    break
                except IntegrityError:
                    if attempt == 2:
                        raise
                    logger.warning(
                        'Candidate contact race while saving extracted CV; '
                        'retrying merge once.'
                    )
            assert result is not None
            logger.info(
                'Extracted CV snapshot saved',
                cv_id=str(result.unwrap_value().cv.id),
                duration_ms=round((monotonic() - started) * 1000, 2),
            )
            return result
        except Exception as error:
            return Err(error)

    async def _attempt(
        self, command: UpsertCvDetailCommand, started: float
    ) -> Result[UpsertCvDetailResult, Exception]:
        try:
            result: Result[UpsertCvDetailResult, Exception] | None = None
            async with self.conn.async_sessionmaker() as session, session.begin():
                # Avoid an implicit flush on each query during snapshot assembly.
                session.autoflush = False
                sources = [
                    SQLCandidateRepository,
                    SQLCvRepository,
                    SQLWorkExperienceRepository,
                    SQLEducationRepository,
                    SQLProjectRepository,
                    SQLCertificateRepository,
                    SQLSkillRepository,
                    SQLCvSkillRepository,
                    SQLLanguageRepository,
                    SQLCvLanguageRepository,
                ]
                repos = [
                    _SessionRepository(session, source(self.conn)) for source in sources
                ]
                dto = command.cv_detail
                skills, languages = {}, {}
                for item in dto.skills:
                    skills.setdefault(item.name, item)
                for item in dto.languages:
                    languages.setdefault(item.name, item)
                await repos[6].prepare_names(
                    {
                        name: {
                            'skill_type': (
                                SkillType[item.skill_type]
                                if item.skill_type
                                else SkillType.TECHNICAL
                            )
                        }
                        for name, item in skills.items()
                    }
                )
                await repos[8].prepare_names(
                    {name: {'code': item.code} for name, item in languages.items()}
                )
                local_command = replace(
                    command,
                    cv_detail=dto.model_copy(
                        update={
                            'skills': list(skills.values()),
                            'languages': list(languages.values()),
                        }
                    ),
                )
                result = await UpsertCvDetailHandler(*repos).handle(local_command)
                if not result:
                    raise result.unwrap_error()
                for repo in repos:
                    if repo.removed:
                        await session.execute(
                            delete(repo.model).where(repo.model.id.in_(repo.removed))
                        )
                await session.flush()
            return result
        except IntegrityError:
            # Bubble up so handle() can retry the merge against the winner.
            raise
        except Exception as error:
            return Err(error)
