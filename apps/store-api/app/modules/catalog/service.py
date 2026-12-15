import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.exceptions import ItemArchived, ItemNotFound

from .models import Item, ItemStatus
from .repository import ItemRepository
from .schemas import ItemCreate, ItemUpdate


class ItemService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = ItemRepository(session)

    async def list_items(
        self,
        *,
        status: ItemStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Item]:
        return await self.repo.list_items(
            status=status,
            limit=limit,
            offset=offset,
        )

    async def count_items(
        self,
        *,
        status: ItemStatus | None = None,
    ) -> int:
        return await self.repo.count_items(status=status)

    async def get_item(self, item_id: uuid.UUID) -> Item:
        item = await self.repo.get_item(item_id)
        if item is None:
            raise ItemNotFound(item_id)
        if item.status == ItemStatus.ARCHIVED:
            raise ItemArchived(item_id)
        return item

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
