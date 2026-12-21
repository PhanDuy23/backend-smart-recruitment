from dataclasses import dataclass, replace
from uuid import UUID

from simple_result import Err, Ok, Result

from modules.cv.application.mappers.list_cvs_criteria_mapper import to_list_cvs_criteria
from modules.cv.application.queries.list_cvs_criteria import CvListExpand
from modules.cv.infrastructure.persistence.mappers.cv_list_dto_mapper import (
    to_cv_detail_dto,
    to_cv_list_basic_dto,
    to_cv_list_summary_dto,
)
from modules.cv.infrastructure.persistence.repositories.cv_list_repository import (
    SQLCvListRepository,
)
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO
from modules.cv.presentation.dtos.cv_list_summary import CvListSummaryDTO
from modules.cv.presentation.dtos.list_cv_filter import ListCvsFilterRequestDTO
from shared.application.instrumentation import ListingUseCaseInstrumentation


@dataclass
class ListCvsCommand:
    filter: ListCvsFilterRequestDTO
    assigned_hr_id: UUID | None = None


@dataclass
class ListCvsResult:
    items: list[CvDetailDTO | CvListSummaryDTO]
    total: int
    page: int
    page_size: int
    skip: int


class ListCvsHandler:
    def __init__(self, cv_list_repo: SQLCvListRepository) -> None:
        self._cv_list_repo = cv_list_repo
        self._instrumentation = ListingUseCaseInstrumentation()

    async def handle(self, command: ListCvsCommand) -> Result[ListCvsResult, Exception]:
        self._instrumentation.before()
        criteria = to_list_cvs_criteria(command.filter)
        if command.assigned_hr_id is not None:
            criteria = replace(criteria, assigned_hr_id=command.assigned_hr_id)

        try:
            models, levels, total, jd_match_by_id = await self._cv_list_repo.list_filtered(
                criteria,
            )
        except Exception as error:
            self._instrumentation.error(error)
            return Err(error)

        expand = criteria.expand
        if expand == CvListExpand.FULL:
            items: list[CvDetailDTO | CvListSummaryDTO] = [
                to_cv_detail_dto(cv, levels, jd_match=jd_match_by_id.get(cv.id))
                for cv in models
            ]
        elif expand == CvListExpand.BASIC:
            items = [
                to_cv_list_basic_dto(
                    cv,
                    levels,
                    include_final_score=True,
                    jd_match=jd_match_by_id.get(cv.id),
                )
                for cv in models
            ]
        else:
            items = [
                to_cv_list_summary_dto(
                    cv, levels, jd_match=jd_match_by_id.get(cv.id)
                )
                for cv in models
            ]

        result = ListCvsResult(
            items=items,
            total=total,
            page=criteria.page,
            page_size=criteria.page_size,
            skip=criteria.skip,
        )
        self._instrumentation.after(result.items)  # type: ignore[arg-type]
        return Ok(result)
