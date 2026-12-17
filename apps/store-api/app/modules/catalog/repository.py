import uuid

from sqlalchemy import exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models import Item, ItemStatus


def _escape_like(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )


class ItemRepository:
    def __init__(self, session: AsyncSession):
        self.model = Item
        self.session = session

    async def exists(self, item_id: uuid.UUID) -> bool:
        statement = select(
            exists().where(
                self.model.id == item_id,
            ),
        )
        _exists = await self.session.scalar(statement)
        return bool(_exists)

    async def count_items(
        self,
        *,
        status: ItemStatus | None = None,
        q: str | None = None,
    ) -> int:
        statement = select(func.count()).select_from(self.model)
        if status is not None:
            statement = statement.where(
                self.model.status == status,
            )
        if q is not None:
            statement = statement.where(
                self.model.name.ilike(f"%{_escape_like(q)}%", escape="\\"),
            )
        total = await self.session.scalar(statement)
        return total or 0

    async def list_items(
        self,
        *,
        status: ItemStatus | None = None,
        q: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Item]:
        statement = select(self.model)
        if status is not None:
            statement = statement.where(
                self.model.status == status,
            )
        if q is not None:
            statement = statement.where(
                self.model.name.ilike(f"%{_escape_like(q)}%", escape="\\"),
            )
        statement = (
            statement.order_by(self.model.name, self.model.id)
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.scalars(statement)
        return list(result.all())

    async def count_out_of_stock(self) -> int:
        statement = (
            select(func.count())
            .select_from(self.model)
            .where(
                self.model.status == ItemStatus.ACTIVE,
                self.model.stock == 0,
            )
        )
        total = await self.session.scalar(statement)
        return total or 0

    async def count_low_stock(self, threshold: int) -> int:
        statement = (
            select(func.count())
            .select_from(self.model)
            .where(
                self.model.status == ItemStatus.ACTIVE,
                self.model.stock <= threshold,
            )
        )
        total = await self.session.scalar(statement)
        return total or 0

    async def list_low_stock(
        self,
        *,
        threshold: int,
        limit: int,
    ) -> list[Item]:
        statement = (
            select(self.model)
            .where(
                self.model.status == ItemStatus.ACTIVE,
                self.model.stock <= threshold,
            )
            .order_by(
                self.model.stock,
                self.model.name,
                self.model.id,
            )
            .limit(limit)
        )
        result = await self.session.scalars(statement)
        return list(result.all())

    async def get_item(self, item_id: uuid.UUID) -> Item | None:
        statement = select(self.model).where(
            self.model.id == item_id,
        )
        item = await self.session.scalar(statement)
        return item

    async def get_items(self, item_ids: set[uuid.UUID]) -> list[Item]:
        statement = select(self.model).where(self.model.id.in_(item_ids))
        result = await self.session.scalars(statement)
        return list(result.all())

    async def create_item(self, item: Item) -> Item:
        self.session.add(item)
        await self.session.flush()
        return item

    async def decrement_stock(self, item_id: uuid.UUID, quantity: int) -> bool:
        statement = (
            update(self.model)
            .where(
                self.model.id == item_id,
                self.model.status == ItemStatus.ACTIVE,
                self.model.stock >= quantity,
            )
            .values(stock=self.model.stock - quantity)
            .execution_options(synchronize_session=False)
            .returning(self.model.id)
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none() is not None

    async def restore_stock(self, item_id: uuid.UUID, quantity: int) -> None:
        statement = (
            update(self.model)
            .where(self.model.id == item_id)
            .values(stock=self.model.stock + quantity)
            .execution_options(synchronize_session=False)
        )
        await self.session.execute(statement)
