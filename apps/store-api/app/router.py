from fastapi import APIRouter

from .modules.catalog.router import router as catalog_router
from .modules.orders.router import router as orders_router

router = APIRouter(prefix="/api/v1")


router.include_router(catalog_router)
router.include_router(orders_router)
