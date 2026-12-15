import logging

from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import text

from app.core.schemas import DatabaseHealthResponse, HealthResponse, HealthStatus

router = APIRouter(tags=["health"])

logger = logging.getLogger(__name__)


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status=HealthStatus.OK)


@router.get("/health/db", response_model=DatabaseHealthResponse)
async def health_db(request: Request) -> DatabaseHealthResponse:
    try:
        async with request.app.state.engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception as e:
        logger.exception("database health check failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="database unavailable",
        ) from e

    return DatabaseHealthResponse(
        status=HealthStatus.OK,
        database=HealthStatus.OK,
    )
