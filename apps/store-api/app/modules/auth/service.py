import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from .exceptions import (
    InvalidCredentials,
    UserAlreadyExists,
    UserDisabled,
    UserNotFound,
)
from .models import User, UserRole
from .repository import UserRepository
from .security import create_access_token, hash_password, verify_password


def normalize_email(email: str) -> str:
    return email.strip().lower()


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = UserRepository(session)

    async def login(self, email: str, password: str) -> tuple[User, str]:
        user = await self.repo.get_by_email(normalize_email(email))
        if user is None or not verify_password(password, user.password_hash):
            raise InvalidCredentials()
        if not user.is_active:
            raise InvalidCredentials()
        return user, create_access_token(user)

    async def get_active_user(self, user_id: uuid.UUID) -> User:
        user = await self.repo.get_user(user_id)
        if user is None:
            raise UserNotFound(user_id)
        if not user.is_active:
            raise UserDisabled(user_id)
        return user

    async def create_user(
        self,
        *,
        email: str,
        password: str,
        role: UserRole = UserRole.OWNER,
    ) -> User:
        normalized = normalize_email(email)
        if await self.repo.get_by_email(normalized) is not None:
            raise UserAlreadyExists(normalized)

        user = User(
            email=normalized,
            password_hash=hash_password(password),
            role=role,
        )
        try:
            await self.repo.create_user(user)
            await self.session.commit()
        except IntegrityError as e:
            await self.session.rollback()
            raise UserAlreadyExists(normalized) from e
        except Exception:
            await self.session.rollback()
            raise
        return user
