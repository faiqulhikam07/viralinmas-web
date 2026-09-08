from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.rbac import require_admin_or_owner
from app.db.session import get_db
from app.models import AdminUser
from app.schemas.analytics import AnalyticsOverviewResponse
from app.schemas.common import ApiResponse
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview", response_model=ApiResponse[AnalyticsOverviewResponse])
def get_analytics_overview(
    period: str = Query("monthly", description="Time period: daily, weekly, monthly"),
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
):
    """Get comprehensive analytics overview with revenue, package performance, and retention data"""
    analytics_service = AnalyticsService(db)
    overview = analytics_service.get_analytics_overview(period)
    return ApiResponse(data=overview)