from __future__ import annotations

from typing import Any
from uuid import UUID

from simple_result import Err, Ok, Result
from sqlactive import DBConnection

from modules.ai.embed.embeding_main import build_embed_input
from modules.ai.embed.schedule_embed import schedule_embedding_cv
from modules.cv.application.exceptions import CvNotFoundError
from modules.cv.application.services.cv_detail_loader import RepositoryCvDetailLoader
from modules.cv.application.services.cv_detail_merge import anchor_candidate_id, merge_cv_detail
from modules.cv.application.services.experience_months_sync import (
    persist_experience_months_sync,
    recompute_experience_stats,
)
from modules.cv.application.use_cases.partial_update_candidate import (
    PartialUpdateCandidateHandler,
)
from modules.cv.application.use_cases.upsert_cv_detail import (
    UpsertCvDetailCommand,
    UpsertCvDetailHandler,
)
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO
from modules.cv.presentation.dtos.partial_update import PartialUpdateCvRequestDTO


class PartialUpdateCvHandler:
    def __init__(
        self,
        loader: RepositoryCvDetailLoader,
        upsert: UpsertCvDetailHandler,
        candidate_patch: PartialUpdateCandidateHandler,
        db_conn: DBConnection,
    ) -> None:
        self._loader = loader
        self._upsert = upsert
        self._candidate_patch = candidate_patch
        self._db_conn = db_conn

    async def handle(
        self,
        cv_id: UUID,
        actor_id: UUID,
        dto: PartialUpdateCvRequestDTO,
        *,
        background_tasks: Any | None = None,
    ) -> Result[CvDetailDTO, Exception]:
        current = await self._loader.load(cv_id)
        if current is None:
            return Err(CvNotFoundError(cv_id))

        if 'candidate' in dto.model_fields_set and dto.candidate is not None:
            available = await self._candidate_patch.ensure_contact_available(
                anchor_candidate_id(current),
                dto.candidate,
            )
            if not available:
                return Err(available.unwrap_error())

        merged, cv_level_id_set = merge_cv_detail(current, dto)

        command = UpsertCvDetailCommand(
            cv_detail=merged,
            updated_by=actor_id,
            anchor_candidate_id=anchor_candidate_id(merged),
            cv_level_id=dto.cv_level_id if cv_level_id_set else None,
            cv_level_id_set=cv_level_id_set,
            preserve_cv_note=False,
        )
        result = await self._upsert.handle(command)
        if not result:
            return Err(result.unwrap_error())

        reloaded = await self._loader.load(cv_id)
        if reloaded is None:
            return Err(CvNotFoundError(cv_id))

        if 'work_experiences' in dto.model_fields_set or (
            'projects' in dto.model_fields_set
        ):
            stats = recompute_experience_stats(
                reloaded.work_experiences,
                reloaded.projects,
            )
            await persist_experience_months_sync(
                self._db_conn,
                cv_id,
                stats,
                reloaded.total_months_of_experience,
            )
            reloaded = await self._loader.load(cv_id)
            if reloaded is None:
                return Err(CvNotFoundError(cv_id))

        schedule_embedding_cv(
            self._db_conn,
            build_embed_input(reloaded),
            background_tasks=background_tasks,
        )

        return Ok(reloaded)