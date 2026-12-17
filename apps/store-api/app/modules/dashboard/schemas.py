import uuid
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class LowStockItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    price: Decimal
    stock: int


class OrderCountsOut(BaseModel):
    total: int
    pending: int
    paid: int
    cancelled: int


class ItemCountsOut(BaseModel):
    active: int
    out_of_stock: int


class LowStockOut(BaseModel):
    threshold: int
    count: int
    items: list[LowStockItemOut]


class DashboardSummaryOut(BaseModel):
    revenue: Decimal
    orders: OrderCountsOut
    items: ItemCountsOut
    low_stock: LowStockOut
