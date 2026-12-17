import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.db.db import SessionDep
from app.modules.auth.dependencies import require_owner
from app.modules.orders.exceptions import (
    OrderConflict,
    OrderItemUnavailable,
    OrderNotFound,
)
from app.modules.orders.schemas import OrderCreate, OrderOut, OrderPay
from app.modules.orders.service import OrderService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/orders", tags=["orders"])


@router.post(
    "",
    response_model=OrderOut,
    status_code=status.HTTP_201_CREATED,
)
async def checkout(data: OrderCreate, session: SessionDep):
    service = OrderService(session)
    try:
        return await service.checkout(data)
    except OrderItemUnavailable as e:
        logger.exception("order item unavailable")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="item unavailable",
        ) from e


@router.get(
    "/{order_id}",
    response_model=OrderOut,
    status_code=status.HTTP_200_OK,
)
async def get_order(order_id: uuid.UUID, session: SessionDep):
    service = OrderService(session)
    try:
        return await service.get_order(order_id)
    except OrderNotFound as e:
        logger.exception("order not found")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="order not found",
        ) from e


@router.post(
    "/{order_id}/pay",
    response_model=OrderOut,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_owner)],
)
async def pay_order(
    order_id: uuid.UUID,
    session: SessionDep,
    data: OrderPay | None = None,
):
    service = OrderService(session)
    try:
        return await service.pay_order(order_id, data)
    except OrderNotFound as e:
        logger.exception("order not found")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="order not found",
        ) from e
    except OrderConflict as e:
        logger.exception("order cannot be changed")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="order cannot be changed",
        ) from e


@router.post(
    "/{order_id}/cancel",
    response_model=OrderOut,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_owner)],
)
async def cancel_order(order_id: uuid.UUID, session: SessionDep):
    service = OrderService(session)
    try:
        return await service.cancel_order(order_id)
    except OrderNotFound as e:
        logger.exception("order not found")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="order not found",
        ) from e
    except OrderConflict as e:
        logger.exception("order cannot be changed")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="order cannot be changed",
        ) from e
