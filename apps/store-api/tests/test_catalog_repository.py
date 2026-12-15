import uuid
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models import Item, ItemStatus
from app.modules.catalog.repository import ItemRepository


async def _make_item(
    session: AsyncSession,
    *,
    name: str = "Coke 1L",
    stock: int = 10,
    status: ItemStatus = ItemStatus.ACTIVE,
) -> Item:
    item = Item(
        name=name,
        price=Decimal("65.00"),
        stock=stock,
        status=status,
    )
    session.add(item)
    await session.commit()
    return item


async def test_decrement_stock(db_session: AsyncSession) -> None:
    repo = ItemRepository(db_session)
    item = await _make_item(db_session, stock=10)

    decremented = await repo.decrement_stock(item.id, 3)

    assert decremented is True
    await db_session.refresh(item)
    assert item.stock == 7


async def test_decrement_stock_fails_when_insufficient(
    db_session: AsyncSession,
) -> None:
    repo = ItemRepository(db_session)
    item = await _make_item(db_session, stock=2)

    decremented = await repo.decrement_stock(item.id, 3)

    assert decremented is False
    await db_session.refresh(item)
    assert item.stock == 2


async def test_decrement_stock_fails_when_archived(
    db_session: AsyncSession,
) -> None:
    repo = ItemRepository(db_session)
    item = await _make_item(
        db_session,
        stock=10,
        status=ItemStatus.ARCHIVED,
    )

    decremented = await repo.decrement_stock(item.id, 1)

    assert decremented is False
    await db_session.refresh(item)
    assert item.stock == 10


async def test_decrement_stock_fails_for_unknown_item(
    db_session: AsyncSession,
) -> None:
    repo = ItemRepository(db_session)

    assert await repo.decrement_stock(uuid.uuid4(), 1) is False


async def test_restore_stock(db_session: AsyncSession) -> None:
    repo = ItemRepository(db_session)
    item = await _make_item(db_session, stock=4)

    await repo.restore_stock(item.id, 3)

    await db_session.refresh(item)
    assert item.stock == 7


async def test_restore_stock_on_archived_item(
    db_session: AsyncSession,
) -> None:
    repo = ItemRepository(db_session)
    item = await _make_item(
        db_session,
        stock=4,
        status=ItemStatus.ARCHIVED,
    )

    await repo.restore_stock(item.id, 3)

    await db_session.refresh(item)
    assert item.stock == 7


async def test_restore_stock_unknown_item_is_noop(
    db_session: AsyncSession,
) -> None:
    repo = ItemRepository(db_session)

    await repo.restore_stock(uuid.uuid4(), 3)


async def test_get_items_returns_only_requested(
    db_session: AsyncSession,
) -> None:
    repo = ItemRepository(db_session)
    first = await _make_item(db_session, name="Coke")
    await _make_item(db_session, name="Milk")

    items = await repo.get_items({first.id, uuid.uuid4()})

    assert [item.id for item in items] == [first.id]
