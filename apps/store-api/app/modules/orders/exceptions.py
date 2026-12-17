import uuid

from .models import OrderStatus


class OrderNotFound(Exception):
    def __init__(self, order_id: uuid.UUID) -> None:
        self.order_id = order_id
        super().__init__(f"order {order_id} not found")


class OrderConflict(Exception):
    def __init__(self, order_id: uuid.UUID, reason: str) -> None:
        self.order_id = order_id
        self.reason = reason
        super().__init__(f"order {order_id} cannot be changed: {reason}")


class OrderItemUnavailable(Exception):
    def __init__(self, item_id: uuid.UUID) -> None:
        self.item_id = item_id
        super().__init__(f"item {item_id} is unavailable")
