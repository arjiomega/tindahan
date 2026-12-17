import uuid

from sqlalchemy import select, update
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
