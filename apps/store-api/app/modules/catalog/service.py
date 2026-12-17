import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.exceptions import (
    InsufficientStock,
    ItemArchived,
    ItemNotFound,
)

from .models import Item, ItemStatus
from .repository import ItemRepository
from .schemas import ItemCreate, ItemUpdate


class ItemService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = ItemRepository(session)

    @staticmethod
    def _normalize_query(q: str | None) -> str | None:
        if q is None:
            return None
        normalized = q.strip()
        return normalized or None

    async def list_items(
        self,
        *,
        status: ItemStatus | None = None,
        q: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Item]:
        return await self.repo.list_items(
            status=status,
            q=self._normalize_query(q),
            limit=limit,
            offset=offset,
        )

    async def count_items(
        self,
        *,
        status: ItemStatus | None = None,
        q: str | None = None,
    ) -> int:
        return await self.repo.count_items(
            status=status,
            q=self._normalize_query(q),
        )

    async def count_out_of_stock(self) -> int:
        return await self.repo.count_out_of_stock()

    async def count_low_stock(self, threshold: int) -> int:
        return await self.repo.count_low_stock(threshold)

    async def list_low_stock(
        self,
        *,
        threshold: int,
        limit: int,
    ) -> list[Item]:
        return await self.repo.list_low_stock(
            threshold=threshold,
            limit=limit,
        )

    async def get_item(self, item_id: uuid.UUID) -> Item:
        item = await self.repo.get_item(item_id)
        if item is None:
            raise ItemNotFound(item_id)
        if item.status == ItemStatus.ARCHIVED:
            raise ItemArchived(item_id)
        return item

    async def get_items(self, item_ids: set[uuid.UUID]) -> list[Item]:
        return await self.repo.get_items(item_ids)

    async def decrement_stock(
        self,
        item_id: uuid.UUID,
        quantity: int,
    ) -> None:
        decremented = await self.repo.decrement_stock(item_id, quantity)
        if not decremented:
            raise InsufficientStock(item_id)

    async def restore_stock(
        self,
        item_id: uuid.UUID,
        quantity: int,
    ) -> None:
        await self.repo.restore_stock(item_id, quantity)

    async def create_item(self, data: ItemCreate) -> Item:
        item = Item(
            name=data.name,
            price=data.price,
            stock=data.stock,
            status=ItemStatus.ACTIVE,
        )
        try:
            await self.repo.create_item(item)
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise
        return item

    async def update_item(
        self,
        item_id: uuid.UUID,
        data: ItemUpdate,
    ) -> Item:
        item = await self.repo.get_item(item_id)
        if item is None:
            raise ItemNotFound(item_id)
        if item.status == ItemStatus.ARCHIVED:
            raise ItemArchived(item_id)

        if data.name is not None:
            item.name = data.name
        if data.price is not None:
            item.price = data.price
        if data.stock is not None:
            item.stock = data.stock

        try:
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise
        return item

    async def archive_item(self, item_id: uuid.UUID) -> Item:
        item = await self.repo.get_item(item_id)
        if item is None:
            raise ItemNotFound(item_id)
        if item.status == ItemStatus.ARCHIVED:
            return item
        item.status = ItemStatus.ARCHIVED
        try:
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise
        return item
