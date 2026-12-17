import uuid
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.exceptions import InsufficientStock
from app.modules.catalog.models import ItemStatus
from app.modules.catalog.service import ItemService
from app.modules.orders.exceptions import (
    OrderConflict,
    OrderItemUnavailable,
    OrderNotFound,
)
from app.modules.orders.models import Order, OrderItem, OrderStatus
from app.modules.orders.repository import OrderRepository
from app.modules.orders.schemas import OrderCreate, OrderItemCreate, OrderPay


class OrderService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = OrderRepository(session)
        self.item_service = ItemService(session)

    @staticmethod
    def _aggregate_quantities(
        lines: list[OrderItemCreate],
    ) -> dict[uuid.UUID, int]:
        quantities: dict[uuid.UUID, int] = {}
        for line in lines:
            quantities[line.item_id] = quantities.get(line.item_id, 0) + line.quantity
        return quantities

    async def checkout(self, data: OrderCreate) -> Order:
        quantities = self._aggregate_quantities(data.items)
        items = await self.item_service.get_items(set(quantities))
        items_by_id = {item.id: item for item in items}

        order_items: list[OrderItem] = []
        total = Decimal(0)
        for item_id in sorted(quantities):
            item = items_by_id.get(item_id)
            if item is None or item.status != ItemStatus.ACTIVE:
                raise OrderItemUnavailable(item_id)
            quantity = quantities[item_id]
            total += item.price * quantity
            order_items.append(
                OrderItem(
                    item_id=item.id,
                    item_name=item.name,
                    unit_price=item.price,
                    quantity=quantity,
                )
            )

        order = Order(
            status=OrderStatus.PENDING,
            total_amount=total,
            contact_phone=data.contact_phone,
            items=order_items,
        )

        try:
            for item_id in sorted(quantities):
                try:
                    await self.item_service.decrement_stock(
                        item_id,
                        quantities[item_id],
                    )
                except InsufficientStock as e:
                    raise OrderItemUnavailable(item_id) from e
            await self.repo.create_order(order)
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise
        return order

    async def get_order(self, order_id: uuid.UUID) -> Order:
        order = await self.repo.get_order(order_id)
        if order is None:
            raise OrderNotFound(order_id)
        return order

    async def list_orders(
        self,
        *,
        status: OrderStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Order]:
        return await self.repo.list_orders(
            status=status,
            limit=limit,
            offset=offset,
        )

    async def count_orders(
        self,
        *,
        status: OrderStatus | None = None,
    ) -> int:
        return await self.repo.count_orders(status=status)

    async def sum_paid_revenue(self) -> Decimal:
        return await self.repo.sum_paid_revenue()

    async def count_orders_by_status(self) -> dict[OrderStatus, int]:
        return await self.repo.count_by_status()

    async def pay_order(
        self,
        order_id: uuid.UUID,
        data: OrderPay | None = None,
    ) -> Order:
        payment_reference = data.payment_reference if data is not None else None
        try:
            updated = await self.repo.transition_status(
                order_id,
                from_status=OrderStatus.PENDING,
                to_status=OrderStatus.PAID,
                payment_reference=payment_reference,
            )
            order = await self.repo.get_order(order_id)
            if order is None:
                raise OrderNotFound(order_id)
            if not updated:
                if order.status == OrderStatus.PAID:
                    await self.session.commit()
                    return order
                raise OrderConflict(order_id, "order is not pending")
            await self.session.commit()
            return order
        except Exception:
            await self.session.rollback()
            raise

    async def cancel_order(self, order_id: uuid.UUID) -> Order:
        try:
            updated = await self.repo.transition_status(
                order_id,
                from_status=OrderStatus.PENDING,
                to_status=OrderStatus.CANCELLED,
            )
            order = await self.repo.get_order(order_id)
            if order is None:
                raise OrderNotFound(order_id)
            if not updated:
                if order.status == OrderStatus.CANCELLED:
                    await self.session.commit()
                    return order
                raise OrderConflict(order_id, "order is not pending")

            quantities: dict[uuid.UUID, int] = {}
            for line in order.items:
                if line.item_id is not None:
                    quantities[line.item_id] = (
                        quantities.get(line.item_id, 0) + line.quantity
                    )
            for item_id in sorted(quantities):
                await self.item_service.restore_stock(
                    item_id,
                    quantities[item_id],
                )
            await self.session.commit()
            return order
        except Exception:
            await self.session.rollback()
            raise
