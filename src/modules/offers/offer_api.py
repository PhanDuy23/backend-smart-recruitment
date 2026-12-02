from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, Query

from modules.auth.presentation.dependencies import require_hr, require_session_viewer
from modules.offers.offer_dtos import (
    OfferCreateRequest,
    OfferMetricsResponse,
    OfferResponse,
    OfferStatusUpdateRequest,
    OfferUpdateRequest,
)
from modules.offers.offer_service import OfferService
from modules.users.domain.entities import User
from shared.presentation.responses import (
    DataResponse,
    PaginatedResponse,
    data_response,
    paginated_response,
)

router = APIRouter(prefix='/offers', tags=['offers'], route_class=DishkaRoute)
Viewer = Annotated[User, Depends(require_session_viewer)]
Writer = Annotated[User, Depends(require_hr)]


@router.get('')
async def list_offers(
    actor: Viewer,
    service: FromDishka[OfferService],
    session_id: Annotated[UUID, Query(description='ID phiên tuyển dụng')],
    status: Annotated[
        str | None,
        Query(description='Lọc theo trạng thái offer'),
    ] = None,
    search: Annotated[
        str | None,
        Query(max_length=255, description='Tìm theo tên/email/SĐT ứng viên'),
    ] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PaginatedResponse[OfferResponse]:
    items, total = await service.list(actor, session_id, status, search, page, page_size)
    return paginated_response(
        data=items,
        total=total,
        page=page,
        page_size=page_size,
        skip=(page - 1) * page_size,
    )


@router.get('/metrics')
async def offer_metrics(
    actor: Viewer,
    service: FromDishka[OfferService],
    session_id: Annotated[UUID, Query(description='ID phiên tuyển dụng')],
) -> DataResponse[OfferMetricsResponse]:
    return data_response(await service.metrics(actor, session_id))


@router.get('/by-cv/{cv_id}')
async def get_offer_by_cv(
    cv_id: UUID,
    actor: Viewer,
    service: FromDishka[OfferService],
) -> DataResponse[OfferResponse]:
    return data_response(await service.get_by_cv(actor, cv_id))


@router.get('/{offer_id}')
async def get_offer(
    offer_id: UUID,
    actor: Viewer,
    service: FromDishka[OfferService],
) -> DataResponse[OfferResponse]:
    return data_response(await service.get(actor, offer_id))


@router.post('', status_code=201)
async def create_offer(
    dto: OfferCreateRequest,
    actor: Writer,
    service: FromDishka[OfferService],
) -> DataResponse[OfferResponse]:
    return data_response(await service.create(actor, dto))


@router.put('/{offer_id}')
async def update_offer(
    offer_id: UUID,
    dto: OfferUpdateRequest,
    actor: Writer,
    service: FromDishka[OfferService],
) -> DataResponse[OfferResponse]:
    return data_response(await service.update(actor, offer_id, dto))


@router.patch('/{offer_id}/status')
async def update_offer_status(
    offer_id: UUID,
    dto: OfferStatusUpdateRequest,
    actor: Writer,
    service: FromDishka[OfferService],
) -> DataResponse[OfferResponse]:
    return data_response(await service.update_status(actor, offer_id, dto))
