from modules.cv.domain.entities.cv_file import CvFile
from shared.presentation.datetime_fields import to_api_datetime
from shared.presentation.dtos import EntityResponseDTO


class CvFileDTO(EntityResponseDTO):
    cv_id: str
    file_name: str
    file_path: str
    file_type: str
    file_size: int
    processing_status: str
    is_primary: bool
    needs_review: bool = False
    extraction_stage: str | None = None

    @classmethod
    def from_entity(cls, entity: CvFile) -> 'CvFileDTO':
        return cls(
            id=str(entity.id),
            cv_id=str(entity.cv_id),
            file_name=entity.file_name,
            file_path=entity.file_path,
            file_type=entity.file_type.value,
            file_size=entity.file_size,
            processing_status=entity.processing_status.value,
            is_primary=entity.is_primary,
            needs_review=bool((entity.extraction_report or {}).get('needs_review')),
            extraction_stage=(entity.extraction_report or {}).get('stage'),
            created_at=to_api_datetime(entity.created_at),
            updated_at=to_api_datetime(entity.updated_at),
        )
