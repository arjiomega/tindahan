import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.core.db.db import SessionDep
from app.core.pagination import build_pagination
from app.modules.auth.dependencies import require_owner
from app.modules.catalog.exceptions import ItemArchived, ItemNotFound
from app.modules.catalog.models import ItemStatus
from app.modules.catalog.schemas import ItemCreate, ItemListOut, ItemOut, ItemUpdate
from app.modules.catalog.service import ItemService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/items", tags=["catalog"])


@router.get("", response_model=ItemListOut)
async def list_items(
    request: Request,
    session: SessionDep,
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, ge=1, le=100),
    q: str | None = Query(default=None, max_length=100),
) -> ItemListOut:
    service = ItemService(session)
    offset = (page - 1) * per_page

    items = await service.list_items(
        status=ItemStatus.ACTIVE,
        q=q,
        limit=per_page,
        offset=offset,
    )
    total = await service.count_items(status=ItemStatus.ACTIVE, q=q)
    meta, links = build_pagination(
        request,
        page=page,
        per_page=per_page,
        total=total,
    )

    return ItemListOut(
        data=[ItemOut.model_validate(item) for item in items],
        meta=meta,
        links=links,
    )


@router.get(
    "/{item_id}",
    response_model=ItemOut,
    status_code=status.HTTP_200_OK,
)
async def get_item(
    item_id: uuid.UUID,
    session: SessionDep,
):
    service = ItemService(session)
    try:
        return await service.get_item(item_id)
    except (ItemNotFound, ItemArchived) as e:
        logger.exception("item not found")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="item not found",
        ) from e


@router.post(
    "",
    response_model=ItemOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_owner)],
)
async def create_item(
    data: ItemCreate,
    session: SessionDep,
):
    service = ItemService(session)
    return await service.create_item(data)


@router.patch(
    "/{item_id}",
    response_model=ItemOut,
    dependencies=[Depends(require_owner)],
)
async def update_item(
    item_id: uuid.UUID,
    data: ItemUpdate,
    session: SessionDep,
):
    service = ItemService(session)

    try:
        return await service.update_item(item_id, data)
    except ItemNotFound as e:
        logger.exception("item not found")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="item not found",
        ) from e
    except ItemArchived as e:
        logger.exception("cannot update archived item")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="item is archived",
        ) from e


@router.post(
    "/{item_id}/archive",
    response_model=ItemOut,
    dependencies=[Depends(require_owner)],
)
async def archive_item(item_id: uuid.UUID, session: SessionDep):
    service = ItemService(session)
    try:
        return await service.archive_item(item_id)
    except ItemNotFound as e:
        logger.exception("item not found")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="item not found",
        ) from e
