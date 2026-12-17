import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.core.db.db import SessionDep
from app.core.schemas import PaginationLinks, PaginationMeta
from app.modules.auth.dependencies import require_owner
from app.modules.catalog.exceptions import ItemArchived, ItemNotFound
from app.modules.catalog.models import ItemStatus
from app.modules.catalog.schemas import ItemCreate, ItemListOut, ItemOut, ItemUpdate
from app.modules.catalog.service import ItemService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/items", tags=["catalog"])


def _page_url(request: Request, page: int, per_page: int) -> str:
    return str(
        request.url.include_query_params(
            page=page,
            per_page=per_page,
        )
    )


@router.get("", response_model=ItemListOut)
async def list_items(
    request: Request,
    session: SessionDep,
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, ge=1, le=100),
) -> ItemListOut:
    service = ItemService(session)
    offset = (page - 1) * per_page

    items = await service.list_items(
        status=ItemStatus.ACTIVE,
        limit=per_page,
        offset=offset,
    )
    total = await service.count_items(status=ItemStatus.ACTIVE)
    total_pages = (total + per_page - 1) // per_page if total else 0

    links = PaginationLinks(
        self=_page_url(request, page, per_page),
        first=_page_url(request, 1, per_page),
        last=_page_url(request, max(total_pages, 1), per_page),
        prev=_page_url(request, page - 1, per_page) if page > 1 else None,
        next=(_page_url(request, page + 1, per_page) if page < total_pages else None),
    )

    return ItemListOut(
        data=[ItemOut.model_validate(item) for item in items],
        meta=PaginationMeta(
            total=total,
            page=page,
            per_page=per_page,
            total_pages=total_pages,
        ),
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
