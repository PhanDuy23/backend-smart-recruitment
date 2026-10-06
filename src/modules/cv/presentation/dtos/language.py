"""Language DTOs.

LanguageDetailDTO flattens CvLanguage + Language into one object so
the frontend does not need to perform an extra join.
"""

from __future__ import annotations

from modules.cv.domain.entities.cv_language import CvLanguage
from modules.cv.domain.entities.language import Language
from shared.presentation.dtos import ResponseDTO


class LanguageDetailDTO(ResponseDTO):
    """CvLanguage + Language flattened."""

    cv_language_id: str
    language_id: str
    name: str
    code: str | None
    proficiency: str | None
    certificate: str | None

    @classmethod
    def from_entities(
        cls, cv_language: CvLanguage, language: Language
    ) -> LanguageDetailDTO:
        return cls(
            cv_language_id=str(cv_language.id),
            language_id=str(language.id),
            name=language.name,
            code=language.code,
            proficiency=(
                cv_language.proficiency.value if cv_language.proficiency else None
            ),
            certificate=cv_language.certificate,
        )
