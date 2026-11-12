import json
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlactive import DBConnection
from sqlalchemy import event

import modules.cv.infrastructure.persistence.models  # noqa: F401
import modules.email_cv.models  # noqa: F401
from modules.cv.application.use_cases.list_cvs import ListCvsCommand, ListCvsHandler
from modules.cv.domain.enums import CvProcessingStatus, CvStatus, SkillType
from modules.cv.infrastructure.persistence.models.orm import BaseModel
from modules.cv.infrastructure.persistence.models.tables.candidate import CandidateModel
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.cv.infrastructure.persistence.models.tables.skill import (
    CvSkillModel,
    SkillModel,
)
from modules.cv.infrastructure.persistence.repositories.cv_list_repository import (
    SQLCvListRepository,
)
from modules.cv.presentation.dtos.list_cv_filter import (
    CvFilterRequestDTO,
    ListCvsFilterRequestDTO,
    SkillFilterItemRequestDTO,
    SkillsFilterRequestDTO,
)
from modules.email_cv.models import GmailCvImport


@pytest.mark.asyncio
async def test_list_cvs_filter_by_skill_and_search() -> None:
    conn = DBConnection('sqlite+aiosqlite:///:memory:')
    event.listen(
        conn.async_engine.sync_engine,
        'connect',
        lambda c, _: c.create_function(
            'jsonb_typeof',
            1,
            lambda s: 'array' if isinstance(json.loads(s), list) else 'object',
        ),
    )
    await conn.init_db(BaseModel)
    try:
        candidate = CandidateModel(
            full_name='Nguyen Van Test',
            email='test@example.com',
            phone_number='0900111222',
        )
        await candidate.save()

        session_id = uuid4()

        cv = CvModel(
            candidate_id=candidate.id,
            recruitment_session_id=session_id,
            title='Backend Developer',
            processing_status=CvProcessingStatus.COMPLETED,
            status=CvStatus.ACTIVE,
            total_months_of_experience=5,
        )
        await cv.save()

        skill = SkillModel(
            name='Python',
            skill_type=SkillType.TECHNICAL,
        )
        await skill.save()
        cv_skill = CvSkillModel(
            cv_id=cv.id,
            skill_id=skill.id,
            months_of_experience=4,
        )
        await cv_skill.save()

        handler = ListCvsHandler(cv_list_repo=SQLCvListRepository(conn))

        miss = await handler.handle(
            ListCvsCommand(
                filter=ListCvsFilterRequestDTO(
                    recruitment_session_id=session_id,
                    search='not-found',
                ),
            )
        )
        assert miss.unwrap_value().total == 0

        hit = await handler.handle(
            ListCvsCommand(
                filter=ListCvsFilterRequestDTO(
                    recruitment_session_id=session_id,
                    search='nguyen',
                    cv=CvFilterRequestDTO(status=CvStatus.ACTIVE),
                    skills=SkillsFilterRequestDTO(
                        items=[SkillFilterItemRequestDTO(name='Python', min_months=3)]
                    ),
                ),
            )
        )
        assert hit
        body = hit.unwrap_value()
        assert body.total == 1
        assert body.items[0].title == 'Backend Developer'
        assert body.items[0].candidate.email == 'test@example.com'

        # Test advanced filters (title, address, experience) - verifies no Boolean value TypeError
        adv_hit = await handler.handle(
            ListCvsCommand(
                filter=ListCvsFilterRequestDTO(
                    recruitment_session_id=session_id,
                    cv=CvFilterRequestDTO(
                        title='Backend',
                        min_total_months=1,
                        max_total_months=12,
                    ),
                ),
            )
        )
        assert adv_hit
        assert adv_hit.unwrap_value().total == 1
        async with conn.async_sessionmaker() as session, session.begin():
            session.add(
                GmailCvImport(
                    id='a' * 64,
                    mailbox='jobs@example.invalid',
                    message_id='test',
                    part_id='0',
                    sender='test@example.invalid',
                    subject='CV',
                    filename='cv.pdf',
                    s3_key='test',
                    cv_id=cv.id,
                    cv_file_id=uuid4(),
                    imported_at=datetime.now(UTC),
                    intake_status='PENDING_REVIEW',
                    routing_reason='SUBJECT_CODE',
                    recipient_addresses='[]',
                )
            )
        with_gmail_import = await handler.handle(
            ListCvsCommand(
                filter=ListCvsFilterRequestDTO(recruitment_session_id=session_id)
            )
        )
        # List is not filtered by Gmail intake_status; CV remains visible.
        assert with_gmail_import.unwrap_value().total == 1
    finally:
        await conn.close()
