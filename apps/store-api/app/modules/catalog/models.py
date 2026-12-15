# Item

import uuid
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import UUID, CheckConstraint, Integer, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db.base import Base


class ItemStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class Item(Base):
    __tablename__ = "items"
    __table_args__ = (
        CheckConstraint("price >= 0", name="price_non_negative"),
        CheckConstraint("stock >= 0", name="stock_non_negative"),
        CheckConstraint("status IN ('active', 'archived')", name="status_valid"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid7,
    )

    name: Mapped[str] = mapped_column(String(255))
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    stock: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
    )
    status: Mapped[ItemStatus] = mapped_column(
        String(20),
        default=ItemStatus.ACTIVE,
        server_default=ItemStatus.ACTIVE.value,
    )
