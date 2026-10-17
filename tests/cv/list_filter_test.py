from uuid import uuid4

import pytest
from sqlactive import DBConnection

import modules.cv.infrastructure.persistence.models  # noqa: F401
from modules.cv.application.use_cases.list_cvs import ListCvsCommand, ListCvsHandler
from modules.cv.domain.enums import CvProcessingStatus, CvStatus, SkillType
from modules.cv.infrastructure.persistence.models.orm import BaseModel
from modules.cv.infrastructure.persistence.models.tables.candidate import CandidateModel
from modules.cv.infrastructure.persistence.models.tables.cv import CvModel
from modules.cv.infrastructure.persistence.models.tables.skill import CvSkillModel, SkillModel
from modules.cv.infrastructure.persistence.repositories.cv_list_repository import (
    SQLCvListRepository,
)
from modules.cv.presentation.dtos.list_cv_filter import (
    CvFilterRequestDTO,
    ListCvsFilterRequestDTO,
    SkillFilterItemRequestDTO,
    SkillsFilterRequestDTO,
)

_TENANT = uuid4()


@pytest.mark.asyncio
async def test_list_cvs_filter_by_skill_and_search() -> None:
    conn = DBConnection('sqlite+aiosqlite:///:memory:')
    await conn.init_db(BaseModel)
    try:
        candidate = CandidateModel(
            tenant_id=_TENANT,
            full_name='Nguyen Van Test',
            email='test@example.com',
            phone_number='0900111222',
        )
        await candidate.save()

        cv = CvModel(
            tenant_id=_TENANT,
            candidate_id=candidate.id,
            title='Backend Developer',
            processing_status=CvProcessingStatus.COMPLETED,
            status=CvStatus.ACTIVE,
            total_months_of_experience=5,
        )
        await cv.save()

        skill = SkillModel(
            tenant_id=_TENANT,
            name='Python',
            skill_type=SkillType.TECHNICAL,
        )
        await skill.save()
        cv_skill = CvSkillModel(
            tenant_id=_TENANT,
            cv_id=cv.id,
            skill_id=skill.id,
            months_of_experience=4,
        )
        await cv_skill.save()

        handler = ListCvsHandler(cv_list_repo=SQLCvListRepository(conn))

        miss = await handler.handle(
            ListCvsCommand(
                tenant_id=_TENANT,
                filter=ListCvsFilterRequestDTO(search='not-found'),
            )
        )
        assert miss.unwrap_value().total == 0

        hit = await handler.handle(
            ListCvsCommand(
                tenant_id=_TENANT,
                filter=ListCvsFilterRequestDTO(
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
                tenant_id=_TENANT,
                filter=ListCvsFilterRequestDTO(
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
    finally:
        await conn.close()

