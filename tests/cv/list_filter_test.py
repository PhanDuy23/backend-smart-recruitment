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
    SortRequestDTO,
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
            skill_type=SkillType.BACKEND,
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


def test_jd_cv_similarity_sort_has_no_cartesian_product_warning() -> None:
    import warnings
    from sqlalchemy import select
    from modules.cv.application.queries.list_cvs_criteria import (
        CvListSortCriteria,
        CvListSortField,
        ListCvsCriteria,
        SortOrder,
    )
    from modules.cv.infrastructure.persistence.queries.cv_list_query import (
        apply_sort,
        build_cv_list_id_query,
    )

    session_id = uuid4()
    jd_id = uuid4()
    criteria = ListCvsCriteria(
        recruitment_session_id=session_id,
        sort=CvListSortCriteria(
            field=CvListSortField.JD_CV_SIMILARITY,
            order=SortOrder.DESC,
        ),
    )
    id_query = build_cv_list_id_query(criteria)
    base_stmt = (
        select(CvModel.id)
        .join(CandidateModel, CvModel.candidate_id == CandidateModel.id)
        .where(CvModel.id.in_(id_query))
    )

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        sorted_stmt = apply_sort(
            base_stmt,
            criteria,
            jd_id=jd_id,
            allowed_cv_ids=id_query,
        )
        sql_text = str(sorted_stmt)

    sa_warnings = [str(w.message) for w in caught if 'cartesian' in str(w.message).lower()]
    assert sa_warnings == []
    assert 'LEFT OUTER JOIN' in sql_text
    assert 'cvs.id IN' in sql_text


@pytest.mark.asyncio
async def test_list_cvs_basic_expand_returns_final_score_with_or_without_score_sort() -> None:
    conn = DBConnection('sqlite+aiosqlite:///:memory:')
    await conn.init_db(BaseModel)
    try:
        candidate = CandidateModel(
            full_name='Tran Thi Basic',
            email='basic@example.com',
            phone_number='0912345678',
        )
        await candidate.save()

        session_id = uuid4()
        cv = CvModel(
            candidate_id=candidate.id,
            recruitment_session_id=session_id,
            title='QA Engineer',
            summary='Short summary',
            processing_status=CvProcessingStatus.COMPLETED,
            status=CvStatus.ACTIVE,
            final_score=88.5,
            score={'final_score': 88.5, 'weighted_sum': 88.5},
        )
        await cv.save()

        handler = ListCvsHandler(cv_list_repo=SQLCvListRepository(conn))

        basic_default = await handler.handle(
            ListCvsCommand(
                filter=ListCvsFilterRequestDTO(
                    recruitment_session_id=session_id,
                    expand='basic',
                ),
            )
        )
        default_item = basic_default.unwrap_value().items[0]
        assert default_item.candidate.full_name == 'Tran Thi Basic'
        assert default_item.summary == 'Short summary'
        assert default_item.final_score == 88.5
        assert default_item.jd_match is None

        basic_sorted_score = await handler.handle(
            ListCvsCommand(
                filter=ListCvsFilterRequestDTO(
                    recruitment_session_id=session_id,
                    expand='basic',
                    sort=SortRequestDTO(field='final_score', order='desc'),
                ),
            )
        )
        score_item = basic_sorted_score.unwrap_value().items[0]
        assert score_item.final_score == 88.5
        assert score_item.jd_match is None

        summary_res = await handler.handle(
            ListCvsCommand(
                filter=ListCvsFilterRequestDTO(
                    recruitment_session_id=session_id,
                    expand='summary',
                ),
            )
        )
        summary_item = summary_res.unwrap_value().items[0]
        assert summary_item.summary == 'Short summary'
        assert summary_item.final_score == 88.5
        assert summary_item.jd_match is None

        full_res = await handler.handle(
            ListCvsCommand(
                filter=ListCvsFilterRequestDTO(
                    recruitment_session_id=session_id,
                    expand='full',
                ),
            )
        )
        full_item = full_res.unwrap_value().items[0]
        assert full_item.final_score == 88.5
        assert full_item.score == {'final_score': 88.5, 'weighted_sum': 88.5}
        assert full_item.jd_match is None

        draft_cv = CvModel(
            candidate_id=candidate.id,
            recruitment_session_id=session_id,
            title='Draft Engineer',
            processing_status=CvProcessingStatus.COMPLETED,
            status=CvStatus.DRAFT,
        )
        await draft_cv.save()

        grouped_active = await handler.handle(
            ListCvsCommand(
                filter=ListCvsFilterRequestDTO(
                    recruitment_session_id=session_id,
                    expand='basic',
                    cv=CvFilterRequestDTO(statuses=[CvStatus.ACTIVE, CvStatus.DRAFT]),
                ),
            )
        )
        assert grouped_active.unwrap_value().total == 2

        all_sessions = await handler.handle(
            ListCvsCommand(
                filter=ListCvsFilterRequestDTO(
                    recruitment_session_id=None,
                    expand='basic',
                ),
            )
        )
        assert all_sessions.unwrap_value().total == 2

        hydrated_phase2 = await handler.handle(
            ListCvsCommand(
                filter=ListCvsFilterRequestDTO(
                    recruitment_session_id=session_id,
                    expand='full',
                    cv=CvFilterRequestDTO(ids=[cv.id]),
                ),
            )
        )
        hydrated_items = hydrated_phase2.unwrap_value().items
        assert len(hydrated_items) == 1
        assert hydrated_items[0].id == str(cv.id)
        assert hydrated_items[0].score == {'final_score': 88.5, 'weighted_sum': 88.5}
    finally:
        await conn.close()


@pytest.mark.asyncio
async def test_list_cvs_filter_returns_error_reason_for_all_expands() -> None:
    conn = DBConnection('sqlite+aiosqlite:///:memory:')
    await conn.init_db(BaseModel)
    try:
        candidate = CandidateModel(
            full_name='Failed CV',
            email='failed@example.com',
        )
        await candidate.save()
        session_id = uuid4()
        reason = 'Gemini extraction timed out'
        cv = CvModel(
            candidate_id=candidate.id,
            recruitment_session_id=session_id,
            title='Backend',
            processing_status=CvProcessingStatus.FAILED,
            status=CvStatus.ACTIVE,
            error_reason=reason,
        )
        await cv.save()

        handler = ListCvsHandler(cv_list_repo=SQLCvListRepository(conn))
        for expand in ('basic', 'summary', 'full'):
            result = await handler.handle(
                ListCvsCommand(
                    filter=ListCvsFilterRequestDTO(
                        recruitment_session_id=session_id,
                        expand=expand,  # type: ignore[arg-type]
                    ),
                )
            )
            item = result.unwrap_value().items[0]
            assert item.error_reason == reason
    finally:
        await conn.close()


@pytest.mark.asyncio
async def test_require_interview_participant_allows_technical_interviewer() -> None:
    from types import SimpleNamespace
    from fastapi import HTTPException
    from modules.auth.presentation.dependencies import (
        require_interview_participant,
        require_session_viewer,
    )
    from modules.users.domain.enums import Role

    interviewer = SimpleNamespace(role=Role.TECHNICAL_INTERVIEWER)
    assert await require_interview_participant(interviewer) is interviewer  # type: ignore[arg-type]

    with pytest.raises(HTTPException) as exc_info:
        await require_session_viewer(interviewer)  # type: ignore[arg-type]
    assert exc_info.value.status_code == 403



@pytest.mark.asyncio
async def test_session_cv_filter_summary_and_detail_scope() -> None:
    conn = DBConnection('sqlite+aiosqlite:///:memory:')
    await conn.init_db(BaseModel)
    try:
        session_id = uuid4()
        candidate = CandidateModel(full_name='Test')
        await candidate.save()
        rows = []
        for sid, status in (
            (session_id, CvStatus.ACTIVE),
            (session_id, CvStatus.DRAFT),
            (session_id, CvStatus.CV_PASSED),
            (uuid4(), CvStatus.ACTIVE),
        ):
            row = CvModel(
                candidate_id=candidate.id, recruitment_session_id=sid,
                title='Data Analyst', status=status,
                processing_status=CvProcessingStatus.COMPLETED,
            )
            await row.save()
            rows.append(str(row.id))

        handler = ListCvsHandler(cv_list_repo=SQLCvListRepository(conn))
        for expand, filters, expected in (
            ('summary', {'statuses': ['ACTIVE', 'DRAFT']}, rows[:2]),
            ('summary', {'statuses': ['HIRED']}, []),
            ('summary', {'statuses': []}, rows[:3]),
            ('summary', {'status': 'CV_PASSED'}, rows[2:3]),
            ('full', {'ids': [rows[1], rows[3]]}, rows[1:2]),
        ):
            dto = ListCvsFilterRequestDTO.model_validate({
                'recruitment_session_id': session_id, 'expand': expand, 'cv': filters,
            })
            result = (await handler.handle(ListCvsCommand(filter=dto))).unwrap_value()
            assert result.total == len(expected)
            assert {item.id for item in result.items} == set(expected)
    finally:
        await conn.close()
