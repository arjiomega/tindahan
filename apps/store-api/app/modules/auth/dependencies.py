import uuid
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.db.db import SessionDep

from .exceptions import UserDisabled, UserNotFound
from .models import User, UserRole
from .security import decode_access_token
from .service import AuthService

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    session: SessionDep,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
) -> User:
    if credentials is None:
        raise _unauthorized()

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError) as e:
        raise _unauthorized() from e

    service = AuthService(session)
    try:
        return await service.get_active_user(user_id)
    except (UserNotFound, UserDisabled) as e:
        raise _unauthorized() from e


async def require_owner(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if user.role != UserRole.OWNER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="forbidden",
        )
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]
OwnerDep = Annotated[User, Depends(require_owner)]
