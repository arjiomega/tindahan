from fastapi import APIRouter

from .modules.catalog.router import router as catalog_router

router = APIRouter(prefix="/api/v1")


router.include_router(catalog_router)
