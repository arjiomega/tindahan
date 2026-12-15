import uuid
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.core.schemas import PaginationLinks, PaginationMeta

from .models import ItemStatus


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    price: Decimal
    stock: int
    status: ItemStatus


class ItemListOut(BaseModel):
    data: list[ItemOut]
    meta: PaginationMeta
    links: PaginationLinks


class ItemCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    price: Decimal = Field(
        ge=0,
        max_digits=12,
        decimal_places=2,
    )
    stock: int = Field(ge=0, default=0)


class ItemUpdate(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
    )
    price: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2,
    )
    stock: int | None = Field(default=None, ge=0)
