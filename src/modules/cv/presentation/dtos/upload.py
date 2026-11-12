from modules.cv.application.use_cases.upload_cv_file import UploadCvFileResult
from modules.cv.presentation.dtos.cv_file import CvFileDTO
from shared.presentation.dtos import ResponseDTO


class UploadCvFileResponseDTO(ResponseDTO):
    candidate_id: str
    cv_id: str
    recruitment_session_id: str
    cv_file: CvFileDTO

    @classmethod
    def from_result(cls, result: UploadCvFileResult) -> 'UploadCvFileResponseDTO':
        return cls(
            candidate_id=str(result.candidate.id),
            cv_id=str(result.cv.id),
            recruitment_session_id=str(result.recruitment_session_id),
            cv_file=CvFileDTO.from_entity(result.cv_file),
        )
