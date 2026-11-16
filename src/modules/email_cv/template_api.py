from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, Query, Response

from modules.auth.presentation.dependencies import require_hr_manager
from modules.email_cv.candidate_email_api import Actor, result
from modules.email_cv.template_dtos import VARIABLES, SaveEmailTemplate
from modules.email_cv.template_service import EmailTemplateService
from modules.users.domain.entities import User

router = APIRouter(
    prefix='/email-templates', tags=['email-templates'], route_class=DishkaRoute
)
Manager = Annotated[User, Depends(require_hr_manager)]


@router.get('/variables')
async def variables(_actor: Actor, response: Response) -> dict[str, object]:
    response.headers['Cache-Control'] = 'no-store'
    return {
        'success': True,
        'data': [
            {'key': name, 'label': label, 'placeholder': '{{' + name + '}}'}
            for name, label in VARIABLES.items()
        ],
    }


@router.get('')
async def listing(
    actor: Actor,
    response: Response,
    service: FromDishka[EmailTemplateService],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    include_inactive: bool = False,
) -> dict[str, object]:
    return await result(
        service.listing(actor, page, page_size, include_inactive), response
    )


@router.post('', status_code=201)
async def create(
    dto: SaveEmailTemplate,
    actor: Manager,
    response: Response,
    service: FromDishka[EmailTemplateService],
) -> dict[str, object]:
    return await result(service.save(actor, dto), response)


@router.put('/{template_id}')
async def update_template(
    template_id: UUID,
    dto: SaveEmailTemplate,
    actor: Manager,
    response: Response,
    service: FromDishka[EmailTemplateService],
) -> dict[str, object]:
    return await result(service.save(actor, dto, template_id), response)


@router.post('/{template_id}/default')
async def make_default(
    template_id: UUID,
    actor: Manager,
    response: Response,
    service: FromDishka[EmailTemplateService],
) -> dict[str, object]:
    return await result(service.make_default(actor, template_id), response)
