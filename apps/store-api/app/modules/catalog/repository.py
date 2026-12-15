from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.base import Base
from app.modules.catalog.models import Item


class ItemRepository(Base):
    def __init__(self, db: AsyncSession):
        self.model = Item

    def list_items(self):
        pass

    def get_item(self):
        pass

    def update_item(self):
        pass

    def create_item(self):
        pass
