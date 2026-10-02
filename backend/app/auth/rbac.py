from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.session import get_current_admin
from app.core.config import settings
from app.db.session import get_db
from app.models import (
    BASELINE_ADMIN_PERMISSIONS,
    AdminPermission,
    AdminPermissionName,
    AdminRole,
    AdminUser,
)


# Legacy ADMIN-readable routers still use ``require_admin_or_owner``. Keep the
# mapping centralized and fail closed so no future ADMIN route can silently
# bypass granular authorization merely by reusing that dependency.
_ADMIN_READ_PATH_PERMISSIONS: tuple[tuple[str, AdminPermissionName], ...] = (
    ("/payment/support", AdminPermissionName.SUPPORT_READ),
    ("/payment/transactions", AdminPermissionName.TRANSACTIONS_READ),
    ("/payment", AdminPermissionName.PAYMENT_READ),
    ("/analytics", AdminPermissionName.ANALYTICS_READ),
    ("/dashboard", AdminPermissionName.DASHBOARD_READ),
    ("/operations", AdminPermissionName.OPERATIONS_READ),
    ("/bot-definitions", AdminPermissionName.BOT_DEFINITIONS_READ),
    ("/bot-instances", AdminPermissionName.BOT_INSTANCES_READ),
    ("/commerce/orders", AdminPermissionName.COMMERCE_READ),
    ("/commerce/payments", AdminPermissionName.COMMERCE_READ),
    ("/catalog/manage", AdminPermissionName.CATALOG_READ),
)


def _admin_api_path(request: Request) -> str:
    path = request.url.path
    prefix = settings.api_v1_prefix.rstrip("/")
    if prefix and path.startswith(f"{prefix}/"):
        return path[len(prefix):]
    return path


def _permission_for_request(request: Request) -> AdminPermissionName | None:
    path = _admin_api_path(request)
    for prefix, permission in _ADMIN_READ_PATH_PERMISSIONS:
        if path == prefix or path.startswith(f"{prefix}/"):
            return permission
    return None


def effective_admin_permissions(db: Session, admin: AdminUser) -> list[str]:
    """Return the current effective read-grant set for authenticated identity.

    OWNER is the deliberate superuser and receives the full declared baseline
    without requiring stored rows. ADMIN values are read from the database on
    each identity request so navigation follows permission revocation without
    issuing a new session. Unknown/non-admin roles receive no grants.
    """
    if admin.role == AdminRole.OWNER:
        return sorted(BASELINE_ADMIN_PERMISSIONS)
    if admin.role != AdminRole.ADMIN:
        return []

    return list(
        db.scalars(
            select(AdminPermission.permission)
            .where(AdminPermission.admin_user_id == admin.id)
            .order_by(AdminPermission.permission)
        ).all()
    )


def _admin_has_permission(
    db: Session,
    admin: AdminUser,
    permission: AdminPermissionName,
) -> bool:
    grant_id = db.scalar(
        select(AdminPermission.id)
        .where(
            AdminPermission.admin_user_id == admin.id,
            AdminPermission.permission == permission.value,
        )
        .limit(1)
    )
    return grant_id is not None


def require_owner(
    current_admin: AdminUser = Depends(get_current_admin),
) -> AdminUser:
    if current_admin.role != AdminRole.OWNER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akses hanya untuk OWNER.",
        )

    return current_admin


def require_admin_or_owner(
    request: Request,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(get_current_admin),
) -> AdminUser:
    if current_admin.role == AdminRole.OWNER:
        return current_admin

    if current_admin.role != AdminRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akses tidak diizinkan.",
        )

    permission = _permission_for_request(request)
    if permission is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission ADMIN untuk route ini belum dikonfigurasi.",
        )

    if not _admin_has_permission(db, current_admin, permission):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission ADMIN tidak mencukupi.",
        )

    return current_admin


def require_permission(permission: AdminPermissionName):
    """Require one exact ADMIN permission while OWNER always bypasses.

    Permission checks are server-authoritative and read the current DB grant on
    every request, so removing a grant takes effect immediately without issuing
    a new session. Unknown/non-admin roles fail closed.
    """

    def dependency(
        db: Session = Depends(get_db),
        current_admin: AdminUser = Depends(get_current_admin),
    ) -> AdminUser:
        if current_admin.role == AdminRole.OWNER:
            return current_admin

        if current_admin.role != AdminRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Akses tidak diizinkan.",
            )

        if not _admin_has_permission(db, current_admin, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permission ADMIN tidak mencukupi.",
            )

        return current_admin

    return dependency
