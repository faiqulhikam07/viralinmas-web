from fastapi import (
    APIRouter,
    Depends,
    Query,
)
from sqlalchemy import (
    or_,
    select,
)
from sqlalchemy.orm import Session

from app.auth.rbac import require_permission
from app.db.session import get_db
from app.models import (
    AdminPermissionName,
    AdminUser,
    AuditLog,
)
from app.schemas.audit_log import (
    AuditLogData,
)
from app.schemas.common import ApiResponse


router = APIRouter(
    prefix="/audit-logs",
    tags=["audit"],
)


@router.get(
    "",
    response_model=ApiResponse[
        list[AuditLogData]
    ],
)
def list_logs(
    user_id: int | None = Query(
        default=None,
        gt=0,
    ),
    limit: int = Query(
        default=50,
        ge=1,
        le=100,
    ),
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(
        require_permission(AdminPermissionName.AUDIT_READ)
    ),
):
    query = select(AuditLog)

    if user_id is not None:
        user_id_text = str(user_id)

        query = query.where(
            or_(
                AuditLog.details[
                    "user_id"
                ].astext == user_id_text,
                AuditLog.resource_id
                == user_id_text,
                AuditLog.resource_id.like(
                    f"{user_id_text}:%"
                ),
            )
        )

    rows = db.scalars(
        query
        .order_by(
            AuditLog.id.desc()
        )
        .limit(limit)
    ).all()

    return ApiResponse(
        data=[
            AuditLogData(
                id=row.id,
                admin_user_id=(
                    row.admin_user_id
                ),
                action=row.action,
                resource_type=(
                    row.resource_type
                ),
                resource_id=(
                    row.resource_id
                ),
                description=(
                    row.description
                ),
                created_at=(
                    row.created_at
                ),
            )
            for row in rows
        ]
    )
