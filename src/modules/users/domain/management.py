from modules.users.domain.entities import User
from modules.users.domain.enums import Role
from modules.users.domain.exceptions import UserManagementError


def check_management(
    actor: User, target: User, changes: dict, delete: bool, admins: int
) -> None:
    if actor.is_deleted or not actor.is_active or actor.role != Role.ADMIN:
        raise UserManagementError('Administrator permission required.', status=403)
    losing_access = (
        delete
        or changes.get('is_active') is False
        or ('role' in changes and changes['role'] != Role.ADMIN)
    )
    if actor.id == target.id and losing_access:
        raise UserManagementError(
            'You cannot delete, disable or demote your own administrator account.'
        )
    if target.role == Role.ADMIN and target.is_active and losing_access and admins <= 1:
        raise UserManagementError('At least one active administrator must remain.')
