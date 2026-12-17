import logging

from fastapi import APIRouter, HTTPException, status

from app.core.config import get_settings
from app.core.db.db import SessionDep

from .dependencies import CurrentUserDep
from .exceptions import InvalidCredentials
from .schemas import LoginRequest, TokenOut, UserOut
from .service import AuthService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/login",
    response_model=TokenOut,
    status_code=status.HTTP_200_OK,
)
async def login(data: LoginRequest, session: SessionDep):
    service = AuthService(session)
    try:
        user, token = await service.login(data.email, data.password)
    except InvalidCredentials as e:
        logger.exception("invalid credentials")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        ) from e

    settings = get_settings()
    return TokenOut(
        access_token=token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserOut.model_validate(user),
    )


@router.get(
    "/me",
    response_model=UserOut,
    status_code=status.HTTP_200_OK,
)
async def me(user: CurrentUserDep):
    return user
