from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.services.analytics_service import dashboard_stats
from app.services.feedback_analytics_service import (
    get_feedback_analytics,
    get_suggestion_performance,
)


router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/dashboard")
async def get_dashboard(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await dashboard_stats(db, current_user.id)


@router.get("/feedback")
async def feedback_analytics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await get_feedback_analytics(db, current_user.id)


@router.get("/suggestion-performance")
async def suggestion_performance(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await get_suggestion_performance(db, current_user.id)
