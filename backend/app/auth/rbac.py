from fastapi import Depends, HTTPException, status

from app.auth.session import get_current_admin
from app.models import AdminRole, AdminUser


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