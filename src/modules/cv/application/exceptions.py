"""Application-level errors for the CV module."""

from __future__ import annotations

from uuid import UUID

from shared.domain.exceptions import ConflictError, NotFoundError


class JdCvSimilaritySortError(Exception):
    """Invalid or unsupported request when sorting by JD–CV embedding similarity."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class CandidateNotFoundError(NotFoundError):
    def __init__(self, id_: UUID) -> None:
        super().__init__(resource='Candidate', id_=id_)


class CvNotFoundError(NotFoundError):
    def __init__(self, id_: UUID) -> None:
        super().__init__(resource='CV', id_=id_)


class CvAttachmentNotFoundError(NotFoundError):
    def __init__(self, cv_id: UUID, detail: str | None = None) -> None:
        super().__init__(resource='CV attachment', id_=cv_id, detail=detail)


class CandidateContactConflictError(ConflictError):
    def __init__(self, *, field: str, value: str) -> None:
        super().__init__(
            detail=f'Another candidate already uses this {field}: {value}.',
            field=field,
            value=value,
        )
