from modules.cv.domain.entities.cv_file import CvFile
from shared.presentation.dtos import EntityResponseDTO


class CvFileDTO(EntityResponseDTO):
    cv_id: str
    tenant_id: str
    file_name: str
    file_path: str
    file_type: str
    file_size: int
    processing_status: str
    is_primary: bool

    @classmethod
    def from_entity(cls, entity: CvFile) -> 'CvFileDTO':
        return cls(
            id=str(entity.id),
            cv_id=str(entity.cv_id),
            tenant_id=str(entity.tenant_id),
            file_name=entity.file_name,
            file_path=entity.file_path,
            file_type=entity.file_type.value,
            file_size=entity.file_size,
            processing_status=entity.processing_status.value,
            is_primary=entity.is_primary,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )
