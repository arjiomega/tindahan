from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.db.db import SessionDep
from app.modules.auth.dependencies import require_owner

from .schemas import DashboardSummaryOut
from .service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get(
    "/summary",
    response_model=DashboardSummaryOut,
    dependencies=[Depends(require_owner)],
)
async def get_dashboard_summary(
    session: SessionDep,
    threshold: Annotated[int, Query(ge=0)] = 5,
) -> DashboardSummaryOut:
    service = DashboardService(session)
    return await service.get_summary(threshold=threshold)
