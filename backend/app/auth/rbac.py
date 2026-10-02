from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.session import get_current_admin
from app.db.session import get_db
from app.models import (
    AdminPermission,
    AdminPermissionName,
    AdminRole,
    AdminUser,
)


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
    current_admin: AdminUser = Depends(get_current_admin),
) -> AdminUser:
    if current_admin.role not in {
        AdminRole.OWNER,
        AdminRole.ADMIN,
    }:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akses tidak diizinkan.",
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

        grant_id = db.scalar(
            select(AdminPermission.id)
            .where(
                AdminPermission.admin_user_id == current_admin.id,
                AdminPermission.permission == permission.value,
            )
            .limit(1)
        )
        if grant_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permission ADMIN tidak mencukupi.",
            )

        return current_admin

    return dependency
