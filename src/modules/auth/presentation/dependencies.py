from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from modules.auth.infrastructure.tokens import (
    AccessTokenService,
    InvalidAccessTokenError,
    TokenConfigurationError,
)
from modules.users.domain.entities import User
from modules.users.domain.enums import Role
from modules.users.domain.interfaces.repositories import UserRepositoryABC

bearer = HTTPBearer(
    auto_error=False,
    scheme_name='BearerAuth',
    description='Paste the access_token returned by POST /api/v1/auth/login.',
)


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail='Invalid or expired credentials.',
        headers={'WWW-Authenticate': 'Bearer'},
    )


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if credentials is None:
        raise unauthorized()
    container = request.state.dishka_container
    tokens = await container.get(AccessTokenService)
    try:
        user_id = tokens.verify(credentials.credentials)
    except InvalidAccessTokenError as error:
        raise unauthorized() from error
    except TokenConfigurationError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail='Authentication is not configured.',
        ) from error
    repository = await container.get(UserRepositoryABC)
    user = await repository.get_by_id(user_id)
    if user is None or not user.is_active or user.is_deleted:
        raise unauthorized()
    return user


async def require_admin(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    # Always use the current database role, not the role in an older JWT.
    if user.role != Role.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Administrator permission required.',
        )
    return user


async def require_hr_manager(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if user.role != Role.HR_MANAGER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='HR Manager permission required.',
        )
    return user


async def require_hr(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if user.role not in (Role.HR, Role.HR_MANAGER):
        raise HTTPException(
            status_code=403, detail='HR or HR Manager permission required.'
        )
    return user


async def require_session_viewer(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if user.role not in (Role.HR_MANAGER, Role.HR, Role.HIRING_MANAGER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Chức năng dành cho HR Manager, HR hoặc Hiring Manager.',
        )
    return user


async def require_interview_participant(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if user.role not in (
        Role.HR_MANAGER,
        Role.HR,
        Role.HIRING_MANAGER,
        Role.TECHNICAL_INTERVIEWER,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Chức năng dành cho HR Manager, HR, Hiring Manager hoặc Interviewer.',
        )
    return user


async def require_availability_editor(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if user.role not in (
        Role.ADMIN,
        Role.HR_MANAGER,
        Role.HR,
        Role.HIRING_MANAGER,
        Role.TECHNICAL_INTERVIEWER,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Chức năng dành cho HR, Interviewer hoặc Hiring Manager.',
        )
    return user
