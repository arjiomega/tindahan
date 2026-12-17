import uuid
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.orders.models import Order, OrderStatus


class OrderRepository:
    def __init__(self, session: AsyncSession):
        self.model = Order
        self.session = session

    async def create_order(self, order: Order) -> Order:
        self.session.add(order)
        await self.session.flush()
        return order

    async def count_orders(
        self,
        *,
        status: OrderStatus | None = None,
    ) -> int:
        statement = select(func.count()).select_from(self.model)
        if status is not None:
            statement = statement.where(self.model.status == status)
        total = await self.session.scalar(statement)
        return total or 0

    async def list_orders(
        self,
        *,
        status: OrderStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Order]:
        statement = select(self.model)
        if status is not None:
            statement = statement.where(self.model.status == status)
        statement = (
            statement.order_by(self.model.id.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.scalars(statement)
        return list(result.all())

    async def sum_paid_revenue(self) -> Decimal:
        statement = select(
            func.coalesce(func.sum(self.model.total_amount), 0),
        ).where(self.model.status == OrderStatus.PAID)
        total = await self.session.scalar(statement)
        return Decimal(str(total or 0))

    async def count_by_status(self) -> dict[OrderStatus, int]:
        statement = select(
            self.model.status,
            func.count(),
        ).group_by(self.model.status)
        result = await self.session.execute(statement)
        return {
            OrderStatus(status): count
            for status, count in result.all()
        }

    async def get_order(self, order_id: uuid.UUID) -> Order | None:
        statement = select(self.model).where(
            self.model.id == order_id,
        )
        order = await self.session.scalar(statement)
        return order

    async def transition_status(
        self,
        order_id: uuid.UUID,
        *,
        from_status: OrderStatus,
        to_status: OrderStatus,
        payment_reference: str | None = None,
    ) -> bool:
        values: dict = {"status": to_status}
        if payment_reference is not None:
            values["payment_reference"] = payment_reference
        statement = (
            update(self.model)
            .where(
                self.model.id == order_id,
                self.model.status == from_status,
            )
            .values(**values)
            .execution_options(synchronize_session="fetch")
            .returning(self.model.id)
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none() is not None
