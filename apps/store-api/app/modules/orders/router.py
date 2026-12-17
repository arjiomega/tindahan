import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.core.db.db import SessionDep
from app.core.pagination import build_pagination
from app.modules.auth.dependencies import require_owner
from app.modules.orders.exceptions import (
    OrderConflict,
    OrderItemUnavailable,
    OrderNotFound,
)
from app.modules.orders.models import OrderStatus
from app.modules.orders.schemas import (
    OrderCreate,
    OrderListOut,
    OrderOut,
    OrderPay,
)
from app.modules.orders.service import OrderService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/orders", tags=["orders"])


@router.get(
    "",
    response_model=OrderListOut,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_owner)],
)
async def list_orders(
    request: Request,
    session: SessionDep,
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=100)] = 20,
    order_status: Annotated[
        OrderStatus | None,
        Query(alias="status"),
    ] = None,
) -> OrderListOut:
    service = OrderService(session)
    offset = (page - 1) * per_page

    orders = await service.list_orders(
        status=order_status,
        limit=per_page,
        offset=offset,
    )
    total = await service.count_orders(status=order_status)
    meta, links = build_pagination(
        request,
        page=page,
        per_page=per_page,
        total=total,
    )

    return OrderListOut(
        data=[OrderOut.model_validate(order) for order in orders],
        meta=meta,
        links=links,
    )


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
