import uuid
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models import Item, ItemStatus
from app.modules.orders.exceptions import OrderItemUnavailable
from app.modules.orders.models import Order, OrderStatus
from app.modules.orders.schemas import OrderCreate, OrderItemCreate
from app.modules.orders.service import OrderService


async def _add_item(
    session: AsyncSession,
    *,
    item_id: uuid.UUID,
    name: str = "Coke 1L",
    price: str = "65.00",
    stock: int = 10,
    status: ItemStatus = ItemStatus.ACTIVE,
) -> Item:
    item = Item(
        id=item_id,
        name=name,
        price=Decimal(price),
        stock=stock,
        status=status,
    )
    session.add(item)
    await session.commit()
    return item


async def test_checkout_rolls_back_partial_stock_decrements(
    db_session: AsyncSession,
) -> None:
    first_id = uuid.UUID(int=1)
    second_id = uuid.UUID(int=2)
    await _add_item(
        db_session,
        item_id=first_id,
        name="Coke",
        stock=5,
    )
    await _add_item(
        db_session,
        item_id=second_id,
        name="Milk",
        stock=2,
    )
    service = OrderService(db_session)

    with pytest.raises(OrderItemUnavailable):
        await service.checkout(
            OrderCreate(
                items=[
                    OrderItemCreate(item_id=first_id, quantity=2),
                    OrderItemCreate(item_id=second_id, quantity=3),
                ],
            ),
        )

    first_stock = await db_session.scalar(
        select(Item.stock).where(Item.id == first_id),
    )
    second_stock = await db_session.scalar(
        select(Item.stock).where(Item.id == second_id),
    )
    order_count = await db_session.scalar(
        select(func.count()).select_from(Order),
    )
    assert first_stock == 5
    assert second_stock == 2
    assert order_count == 0


async def test_cancel_restores_stock_for_archived_item(
    db_session: AsyncSession,
) -> None:
    item_id = uuid.UUID(int=1)
    item = await _add_item(db_session, item_id=item_id, stock=5)
    service = OrderService(db_session)
    order = await service.checkout(
        OrderCreate(
            items=[OrderItemCreate(item_id=item_id, quantity=2)],
        ),
    )
    assert await db_session.scalar(
        select(Item.stock).where(Item.id == item_id),
    ) == 3

    item.status = ItemStatus.ARCHIVED
    await db_session.commit()

    cancelled = await service.cancel_order(order.id)

    assert cancelled.status == OrderStatus.CANCELLED
    assert await db_session.scalar(
        select(Item.stock).where(Item.id == item_id),
    ) == 5
