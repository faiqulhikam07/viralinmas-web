from fastapi import APIRouter,Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.auth.rbac import require_admin_or_owner
from app.db.session import get_db
from app.models import AdminUser,AuditLog
from app.schemas.audit_log import AuditLogData
from app.schemas.common import ApiResponse

router=APIRouter(prefix="/audit-logs",tags=["audit"])

@router.get("",response_model=ApiResponse[list[AuditLogData]])
def list_logs(db:Session=Depends(get_db),current_admin:AdminUser=Depends(require_admin_or_owner)):
    rows=db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(50)).all()
    return ApiResponse(data=[AuditLogData(id=r.id,admin_user_id=r.admin_user_id,action=r.action,resource_type=r.resource_type,resource_id=r.resource_id,description=r.description,created_at=r.created_at) for r in rows])