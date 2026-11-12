from __future__ import annotations

from uuid import UUID

from simple_result import Err, Ok, Result

from modules.cv.application.exceptions import (
    CandidateContactConflictError,
    CandidateNotFoundError,
)
from modules.cv.domain.entities.candidate import Candidate
from modules.cv.domain.enums import Gender
from modules.cv.domain.interfaces.candidate_repository import CandidateRepositoryABC
from modules.cv.presentation.dtos.partial_update import (
    PartialUpdateCandidateNestedDTO,
    PartialUpdateCandidateRequestDTO,
)
from shared.presentation.datetime_fields import to_domain_timestamp


class PartialUpdateCandidateHandler:
    def __init__(self, candidate_repo: CandidateRepositoryABC) -> None:
        self._candidate_repo = candidate_repo

    async def handle(
        self,
        candidate_id: UUID,
        actor_id: UUID,
        dto: PartialUpdateCandidateRequestDTO,
    ) -> Result[Candidate, Exception]:
        entity = await self._candidate_repo.get_by_id(candidate_id)
        if entity is None:
            return Err(CandidateNotFoundError(candidate_id))

        patch = self._patch_from_dto(dto)
        conflict = await self._contact_conflict(entity.id, patch)
        if conflict is not None:
            return Err(conflict)

        patch['updated_by'] = actor_id
        updated = entity.update(patch)

        try:
            saved = await self._candidate_repo.update(updated)
        except Exception as error:
            return Err(error)

        if saved is None:
            return Err(CandidateNotFoundError(candidate_id))
        return Ok(saved)

    async def ensure_contact_available(
        self,
        candidate_id: UUID,
        dto: PartialUpdateCandidateNestedDTO,
    ) -> Result[None, Exception]:
        if not dto.model_fields_set:
            return Ok(None)
        body = PartialUpdateCandidateRequestDTO.model_validate(
            dto.model_dump(exclude_unset=True)
        )
        conflict = await self._contact_conflict(candidate_id, self._patch_from_dto(body))
        if conflict is not None:
            return Err(conflict)
        return Ok(None)

    def _patch_from_dto(
        self, dto: PartialUpdateCandidateRequestDTO | PartialUpdateCandidateNestedDTO
    ) -> dict:
        patch = dto.model_dump(exclude_unset=True)
        if 'date_of_birth' in patch:
            patch['date_of_birth'] = to_domain_timestamp(patch['date_of_birth'])
        if 'gender' in patch and patch['gender'] is not None:
            patch['gender'] = Gender(patch['gender'])
        return patch

    async def _contact_conflict(
        self, candidate_id: UUID, patch: dict
    ) -> CandidateContactConflictError | None:
        email = patch.get('email')
        if email:
            existing = await self._candidate_repo.get_by_email(email)
            if existing and existing.id != candidate_id:
                return CandidateContactConflictError(field='email', value=email)

        phone = patch.get('phone_number')
        if phone:
            existing = await self._candidate_repo.get_by_phone(phone)
            if existing and existing.id != candidate_id:
                return CandidateContactConflictError(field='phone_number', value=phone)
        return None
