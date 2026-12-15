from typing import Annotated, Any
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Body, Depends, HTTPException, Query

from modules.auth.presentation.dependencies import require_hr
from modules.scoring.application.use_cases.ranking_eval import (
    GetSessionRankingEvalHandler,
    PutSessionRankingEvalHandler,
    RankingEvalValidationError,
    RunFixtureRankingEvalHandler,
)
from modules.scoring.evaluation.ranking_dashboard import (
    DEFAULT_NDCG_K,
    DEFAULT_POSITIVE_THRESHOLD,
)
from modules.scoring.presentation.dtos.ranking_eval import RankingEvalLabelsRequest
from modules.scoring.presentation.endpoints import SCORING_PREFIX
from modules.users.domain.entities import User
from shared.domain.exceptions import NotFoundError
from shared.presentation.responses import data_response

router = APIRouter(
    prefix=SCORING_PREFIX,
    tags=['scoring-ranking-eval'],
    route_class=DishkaRoute,
)


def _unwrap_result(result):
    if result:
        return result.unwrap_value()
    err = result.unwrap_error()
    if isinstance(err, NotFoundError):
        raise HTTPException(status_code=404, detail=str(err))
    if isinstance(err, RankingEvalValidationError):
        raise HTTPException(status_code=400, detail=err.message)
    raise err


@router.get('/ranking-eval')
async def get_session_ranking_eval(
    recruitment_session_id: Annotated[UUID, Query()],
    _: Annotated[User, Depends(require_hr)],
    handler: FromDishka[GetSessionRankingEvalHandler],
    k: Annotated[int, Query(ge=1, le=100)] = DEFAULT_NDCG_K,
    positive_threshold: Annotated[float, Query(ge=0, le=3)] = DEFAULT_POSITIVE_THRESHOLD,
):
    return data_response(
        _unwrap_result(
            await handler.handle(
                recruitment_session_id,
                k=k,
                positive_threshold=positive_threshold,
            )
        )
    )


@router.put('/ranking-eval')
async def put_session_ranking_eval(
    body: RankingEvalLabelsRequest,
    _: Annotated[User, Depends(require_hr)],
    handler: FromDishka[PutSessionRankingEvalHandler],
    k: Annotated[int, Query(ge=1, le=100)] = DEFAULT_NDCG_K,
    positive_threshold: Annotated[float, Query(ge=0, le=3)] = DEFAULT_POSITIVE_THRESHOLD,
):
    labels = [item.model_dump() for item in body.labels]
    return data_response(
        _unwrap_result(
            await handler.handle(
                body.recruitment_session_id,
                labels,
                k=k,
                positive_threshold=positive_threshold,
            )
        )
    )


@router.post('/ranking-eval/fixture')
async def post_fixture_ranking_eval(
    _: Annotated[User, Depends(require_hr)],
    handler: FromDishka[RunFixtureRankingEvalHandler],
    body: Annotated[dict[str, Any], Body()],
    k: Annotated[int, Query(ge=1, le=100)] = DEFAULT_NDCG_K,
    positive_threshold: Annotated[float, Query(ge=0, le=3)] = DEFAULT_POSITIVE_THRESHOLD,
):
    payload = body
    if 'cases' not in payload and 'jd' in payload:
        payload = {'cases': [{'jd': payload['jd'], 'cvs': payload['cvs']}]}
    return data_response(
        _unwrap_result(
            await handler.handle(
                payload,
                k=k,
                positive_threshold=positive_threshold,
            )
        )
    )