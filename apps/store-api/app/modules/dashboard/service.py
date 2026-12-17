from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models import ItemStatus
from app.modules.catalog.service import ItemService
from app.modules.orders.models import OrderStatus
from app.modules.orders.service import OrderService

from .schemas import (
    DashboardSummaryOut,
    ItemCountsOut,
    LowStockItemOut,
    LowStockOut,
    OrderCountsOut,
)

LOW_STOCK_LIST_LIMIT = 10


class DashboardService:
    def __init__(self, session: AsyncSession):
        self.item_service = ItemService(session)
        self.order_service = OrderService(session)

    async def get_summary(self, *, threshold: int) -> DashboardSummaryOut:
        revenue = await self.order_service.sum_paid_revenue()
        order_counts = await self.order_service.count_orders_by_status()
        active_items = await self.item_service.count_items(
            status=ItemStatus.ACTIVE,
        )
        out_of_stock = await self.item_service.count_out_of_stock()
        low_stock_count = await self.item_service.count_low_stock(threshold)
        low_stock_items = await self.item_service.list_low_stock(
            threshold=threshold,
            limit=LOW_STOCK_LIST_LIMIT,
        )

        pending = order_counts.get(OrderStatus.PENDING, 0)
        paid = order_counts.get(OrderStatus.PAID, 0)
        cancelled = order_counts.get(OrderStatus.CANCELLED, 0)

        return DashboardSummaryOut(
            revenue=revenue.quantize(Decimal("0.01")),
            orders=OrderCountsOut(
                total=pending + paid + cancelled,
                pending=pending,
                paid=paid,
                cancelled=cancelled,
            ),
            items=ItemCountsOut(
                active=active_items,
                out_of_stock=out_of_stock,
            ),
            low_stock=LowStockOut(
                threshold=threshold,
                count=low_stock_count,
                items=[
                    LowStockItemOut.model_validate(item)
                    for item in low_stock_items
                ],
            ),
        )
