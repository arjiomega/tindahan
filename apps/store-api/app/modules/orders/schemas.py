import uuid
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.core.schemas import PaginationLinks, PaginationMeta

from .models import OrderStatus


class OrderItemCreate(BaseModel):
    item_id: uuid.UUID
    quantity: int = Field(ge=1)


class OrderCreate(BaseModel):
    items: list[OrderItemCreate] = Field(min_length=1)
    contact_phone: str | None = Field(default=None, max_length=20)


class OrderPay(BaseModel):
    payment_reference: str | None = Field(default=None, max_length=100)


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    item_id: uuid.UUID | None
    item_name: str
    unit_price: Decimal
    quantity: int


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: OrderStatus
    total_amount: Decimal
    contact_phone: str | None
    payment_reference: str | None
    items: list[OrderItemOut]


class OrderListOut(BaseModel):
    data: list[OrderOut]
    meta: PaginationMeta
    links: PaginationLinks
