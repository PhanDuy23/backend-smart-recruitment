"""Merge PartialUpdateCvRequestDTO into an existing CvDetailDTO snapshot."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from modules.cv.domain.enums import SkillType
from modules.cv.presentation.dtos.candidate import CandidateDTO
from modules.cv.presentation.dtos.certificate import CertificateDTO
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO
from modules.cv.presentation.dtos.education import EducationDTO
from modules.cv.presentation.dtos.language import LanguageDetailDTO
from modules.cv.presentation.dtos.partial_update import PartialUpdateCvRequestDTO
from modules.cv.presentation.dtos.project import ProjectDTO
from modules.cv.presentation.dtos.skill import SkillDetailDTO
from modules.cv.presentation.dtos.work_experience import WorkExperienceDTO


def _now() -> datetime:
    return datetime.now(UTC)


def _merge_entity_dto[
    T
](
    items: list[Any],
    current: list[T],
    factory: type[T],
    *,
    id_key: str = 'id',
) -> list[T]:
    by_id = {getattr(row, id_key): row for row in current if getattr(row, id_key, None)}
    merged: list[T] = []
    for raw in items:
        data = raw.model_dump() if hasattr(raw, 'model_dump') else dict(raw)
        item_id = data.get(id_key)
        prior = by_id.get(item_id) if item_id else None
        stamp = _now()
        payload = {
            id_key: item_id or str(uuid.uuid4()),
            'created_at': prior.created_at if prior else stamp,
            'updated_at': stamp,
        }
        for key, value in data.items():
            if key in (id_key, 'created_at', 'updated_at'):
                continue
            payload[key] = value
        merged.append(factory.model_validate(payload))
    return merged


def _merge_skill_items(
    items: list[Any], current: list[SkillDetailDTO]
) -> list[SkillDetailDTO]:
    by_id = {item.cv_skill_id: item for item in current}
    merged: list[SkillDetailDTO] = []
    for raw in items:
        data = raw.model_dump()
        prior = by_id.get(data.get('cv_skill_id'))
        skill_type = data.get('skill_type')
        if skill_type == 'technical':
            skill_type = (
                prior.skill_type
                if (
                    prior
                    and prior.skill_type in SkillType
                    and prior.skill_type != SkillType.SOFT
                )
                else SkillType.OTHER
            )
        elif skill_type is None:
            skill_type = prior.skill_type if prior else SkillType.OTHER
        merged.append(
            SkillDetailDTO(
                cv_skill_id=data.get('cv_skill_id') or str(uuid.uuid4()),
                skill_id=data.get('skill_id') or str(uuid.uuid4()),
                skill_type=skill_type,
                name=data['name'],
                description=None,
                months_of_experience=data.get('months_of_experience'),
            )
        )
    return merged


def _merge_language_items(
    items: list[Any], current: list[LanguageDetailDTO]
) -> list[LanguageDetailDTO]:
    merged: list[LanguageDetailDTO] = []
    for raw in items:
        data = raw.model_dump()
        merged.append(
            LanguageDetailDTO(
                cv_language_id=data.get('cv_language_id') or str(uuid.uuid4()),
                language_id=data.get('language_id') or str(uuid.uuid4()),
                name=data['name'],
                code=data.get('code'),
                proficiency=data.get('proficiency'),
                certificate=data.get('certificate'),
            )
        )
    return merged


def merge_cv_detail(
    current: CvDetailDTO, dto: PartialUpdateCvRequestDTO
) -> tuple[CvDetailDTO, bool]:
    """Return merged detail and whether cv_level_id was explicitly sent."""
    updates: dict[str, Any] = {}
    cv_level_id_set = False

    scalar_keys = (
        'title',
        'summary',
        'note',
        'interview_schedule',
        'interview_mode',
        'interview_location',
        'total_months_of_experience',
    )
    for key in scalar_keys:
        if key in dto.model_fields_set:
            updates[key] = getattr(dto, key)

    if 'cv_level_id' in dto.model_fields_set:
        cv_level_id_set = True

    if 'candidate' in dto.model_fields_set and dto.candidate is not None:
        c_patch = dto.candidate.model_dump(exclude_unset=True)
        updates['candidate'] = current.candidate.model_copy(update=c_patch)

    if 'work_experiences' in dto.model_fields_set:
        updates['work_experiences'] = _merge_entity_dto(
            dto.work_experiences or [],
            current.work_experiences,
            WorkExperienceDTO,
        )
    if 'educations' in dto.model_fields_set:
        updates['educations'] = _merge_entity_dto(
            dto.educations or [],
            current.educations,
            EducationDTO,
        )
    if 'projects' in dto.model_fields_set:
        updates['projects'] = _merge_entity_dto(
            dto.projects or [],
            current.projects,
            ProjectDTO,
        )
    if 'certificates' in dto.model_fields_set:
        updates['certificates'] = _merge_entity_dto(
            dto.certificates or [],
            current.certificates,
            CertificateDTO,
        )
    if 'skills' in dto.model_fields_set:
        updates['skills'] = _merge_skill_items(dto.skills or [], current.skills)
    if 'languages' in dto.model_fields_set:
        updates['languages'] = _merge_language_items(
            dto.languages or [],
            current.languages,
        )

    merged = current.model_copy(update=updates)
    return merged, cv_level_id_set


def anchor_candidate_id(detail: CvDetailDTO) -> uuid.UUID:
    return uuid.UUID(detail.candidate.id)
