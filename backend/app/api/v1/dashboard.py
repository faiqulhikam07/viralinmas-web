from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.rbac import require_admin_or_owner
from app.db.session import get_db
from app.models import AdminUser
from app.schemas.common import ApiResponse
from app.schemas.dashboard import DashboardSummary
from app.services.dashboard_service import get_dashboard_summary

router=APIRouter(prefix="/dashboard",tags=["dashboard"])

@router.get("/summary",response_model=ApiResponse[DashboardSummary])
def summary(db: Session=Depends(get_db), current_admin: AdminUser=Depends(require_admin_or_owner)):
    return ApiResponse(data=get_dashboard_summary(db))