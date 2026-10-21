from uuid import UUID

from modules.users.domain.error_codes import ErrorCode
from shared.domain.bases.error import Error


class UserManagementError(Error):
    def __init__(self, detail: str, status: int = 409) -> None:
        super().__init__(
            status=status,
            title='User Management Refused',
            detail=detail,
            code='USER_MANAGEMENT_REFUSED',
        )


class UserAlreadyExistsError(Error):
    def __init__(self) -> None:
        super().__init__(
            status=409,
            title='User Already Exists',
            detail='Email or username already exists.',
            code=ErrorCode.USER_ALREADY_EXISTS,
        )


class UserNotFoundError(Error):
    def __init__(self, id_: UUID) -> None:
        self.id = id_
        super().__init__(
            status=404,
            title='User Not Found',
            detail='The user was not found.',
            code=ErrorCode.USER_NOT_FOUND,
            extra={'user_id': id_},
        )
