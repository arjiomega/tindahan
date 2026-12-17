import uuid
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models import Item
from app.modules.orders.models import Order, OrderItem, OrderStatus
from app.modules.orders.repository import OrderRepository


async def _make_item(
    session: AsyncSession,
    *,
    name: str = "Coke 1L",
) -> Item:
    item = Item(
        name=name,
        price=Decimal("65.00"),
        stock=10,
    )
    session.add(item)
    await session.commit()
    return item


async def _make_order(
    session: AsyncSession,
    item: Item,
    *,
    quantity: int = 2,
) -> Order:
    repo = OrderRepository(session)
    order = Order(
        status=OrderStatus.PENDING,
        total_amount=Decimal("65.00") * quantity,
        items=[
            OrderItem(
                item_id=item.id,
                item_name=item.name,
                unit_price=Decimal("65.00"),
                quantity=quantity,
            ),
        ],
    )
    await repo.create_order(order)
    await session.commit()
    return order


async def test_get_order_loads_items(db_session: AsyncSession) -> None:
    repo = OrderRepository(db_session)
    item = await _make_item(db_session)
    order = await _make_order(db_session, item)
    db_session.expunge_all()

    fetched = await repo.get_order(order.id)

    assert fetched is not None
    assert fetched.id == order.id
    assert fetched.status == OrderStatus.PENDING
    assert fetched.total_amount == Decimal("130.00")
    assert len(fetched.items) == 1
    line = fetched.items[0]
    assert line.item_id == item.id
    assert line.item_name == "Coke 1L"
    assert line.unit_price == Decimal("65.00")
    assert line.quantity == 2


async def test_get_order_returns_none_when_missing(
    db_session: AsyncSession,
) -> None:
    repo = OrderRepository(db_session)

    assert await repo.get_order(uuid.uuid4()) is None


async def test_transition_status_from_pending(
    db_session: AsyncSession,
) -> None:
    repo = OrderRepository(db_session)
    item = await _make_item(db_session)
    order = await _make_order(db_session, item)

    updated = await repo.transition_status(
        order.id,
        from_status=OrderStatus.PENDING,
        to_status=OrderStatus.PAID,
        payment_reference="GCash 123456",
    )
    await db_session.commit()
    await db_session.refresh(order)

    assert updated is True
    assert order.status == OrderStatus.PAID
    assert order.payment_reference == "GCash 123456"


async def test_transition_status_ignores_non_matching_state(
    db_session: AsyncSession,
) -> None:
    repo = OrderRepository(db_session)
    item = await _make_item(db_session)
    order = await _make_order(db_session, item)

    updated = await repo.transition_status(
        order.id,
        from_status=OrderStatus.CANCELLED,
        to_status=OrderStatus.PAID,
    )
    await db_session.commit()
    await db_session.refresh(order)

    assert updated is False
    assert order.status == OrderStatus.PENDING


async def test_transition_status_returns_false_when_missing(
    db_session: AsyncSession,
) -> None:
    repo = OrderRepository(db_session)

    updated = await repo.transition_status(
        uuid.uuid4(),
        from_status=OrderStatus.PENDING,
        to_status=OrderStatus.CANCELLED,
    )

    assert updated is False
