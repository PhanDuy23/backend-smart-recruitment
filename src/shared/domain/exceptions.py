from uuid import UUID

from shared.domain.bases.error import Error
from shared.domain.error_codes import ErrorCode


class AuthenticationError(Error):
    def __init__(
        self,
        detail: str | None = None,
        **extra,
    ) -> None:
        super().__init__(
            status=401,
            title='Authentication Error',
            detail=detail or 'User is not authenticated.',
            code=ErrorCode.AUTHENTICATION_ERROR,
            extra=extra or None,
        )


class AuthorizationError(Error):
    def __init__(
        self,
        detail: str | None = None,
        **extra,
    ) -> None:
        super().__init__(
            status=403,
            title='Insufficient Permissions',
            detail=detail or 'User has not enough permissions.',
            code=ErrorCode.AUTHORIZATION_ERROR,
            extra=extra or None,
        )


class NotFoundError(Error):
    def __init__(
        self,
        resource: str = 'Resource',
        id_: UUID | str | None = None,
        detail: str | None = None,
        **extra,
    ) -> None:
        _detail = detail or (
            f'{resource} with id {id_} not found.' if id_ else f'{resource} not found.'
        )
        super().__init__(
            status=404,
            title='Not Found',
            detail=_detail,
            code=ErrorCode.NOT_FOUND,
            extra=extra or None,
        )


class ConflictError(Error):
    def __init__(
        self,
        detail: str | None = None,
        **extra,
    ) -> None:
        super().__init__(
            status=409,
            title='Conflict',
            detail=detail or 'Resource already exists.',
            code=ErrorCode.CONFLICT,
            extra=extra or None,
        )


class UnprocessableError(Error):
    def __init__(
        self,
        detail: str | None = None,
        **extra,
    ) -> None:
        super().__init__(
            status=422,
            title='Unprocessable Entity',
            detail=detail or 'The request could not be processed.',
            code=ErrorCode.UNPROCESSABLE,
            extra=extra or None,
        )


class UnexpectedError(Error):
    def __init__(
        self,
        detail: str | None = None,
        **extra,
    ) -> None:
        super().__init__(
            status=500,
            title='Internal Server Error',
            detail=detail or 'An unexpected error occurred.',
            code=ErrorCode.UNEXPECTED_ERROR,
            extra=extra or None,
        )


class ValidationError(Error):
    def __init__(
        self,
        detail: str | None = None,
        **extra,
    ) -> None:
        super().__init__(
            status=400,
            title='Validation Error',
            detail=detail or 'The request contains invalid data.',
            code=ErrorCode.VALIDATION_ERROR,
            extra=extra or None,
        )
