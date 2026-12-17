import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.exceptions import (
    InvalidCredentials,
    UserAlreadyExists,
    UserDisabled,
)
from app.modules.auth.models import UserRole
from app.modules.auth.security import verify_password
from app.modules.auth.service import AuthService


async def test_create_user_normalizes_email_and_hashes_password(
    db_session: AsyncSession,
) -> None:
    service = AuthService(db_session)

    user = await service.create_user(
        email="  Owner@Example.COM ",
        password="secret-password",
        role=UserRole.OWNER,
    )

    assert user.email == "owner@example.com"
    assert user.role == UserRole.OWNER
    assert user.is_active is True
    assert user.password_hash != "secret-password"
    assert verify_password("secret-password", user.password_hash)


async def test_create_user_rejects_duplicate_email(
    db_session: AsyncSession,
) -> None:
    service = AuthService(db_session)
    await service.create_user(
        email="owner@example.com",
        password="secret-password",
    )

    with pytest.raises(UserAlreadyExists):
        await service.create_user(
            email="OWNER@example.com",
            password="secret-password",
        )


async def test_login_returns_token_for_valid_credentials(
    db_session: AsyncSession,
) -> None:
    service = AuthService(db_session)
    user = await service.create_user(
        email="owner@example.com",
        password="secret-password",
    )

    logged_in, token = await service.login(
        "OWNER@example.com",
        "secret-password",
    )

    assert logged_in.id == user.id
    assert token


async def test_login_rejects_wrong_password_and_unknown_email(
    db_session: AsyncSession,
) -> None:
    service = AuthService(db_session)
    await service.create_user(
        email="owner@example.com",
        password="secret-password",
    )

    with pytest.raises(InvalidCredentials):
        await service.login("owner@example.com", "wrong-password")
    with pytest.raises(InvalidCredentials):
        await service.login("nobody@example.com", "secret-password")


async def test_disabled_user_cannot_login_or_be_loaded(
    db_session: AsyncSession,
) -> None:
    service = AuthService(db_session)
    user = await service.create_user(
        email="owner@example.com",
        password="secret-password",
    )
    user.is_active = False
    await db_session.commit()

    with pytest.raises(InvalidCredentials):
        await service.login("owner@example.com", "secret-password")
    with pytest.raises(UserDisabled):
        await service.get_active_user(user.id)
