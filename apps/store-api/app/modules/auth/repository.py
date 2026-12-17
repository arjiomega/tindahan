import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import User


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.model = User
        self.session = session

    async def get_by_email(self, email: str) -> User | None:
        statement = select(self.model).where(
            self.model.email == email,
        )
        return await self.session.scalar(statement)

    async def get_user(self, user_id: uuid.UUID) -> User | None:
        statement = select(self.model).where(
            self.model.id == user_id,
        )
        return await self.session.scalar(statement)

    async def create_user(self, user: User) -> User:
        self.session.add(user)
        await self.session.flush()
        return user
