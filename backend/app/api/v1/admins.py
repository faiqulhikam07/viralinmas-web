from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.password import hash_password
from app.auth.rbac import require_owner
from app.db.session import get_db
from app.models import (
    BASELINE_ADMIN_PERMISSIONS,
    AdminPermission,
    AdminRole,
    AdminSession,
    AdminUser,
    AuditLog,
)
from app.schemas.admin import (
    AdminCreate,
    AdminData,
    AdminPermissionUpdate,
    AdminUpdate,
)
from app.schemas.common import ApiResponse
from app.services.auth_service import verify_sensitive_action_password

router = APIRouter(prefix="/admins", tags=["admins"])


def _permissions_for_admin(db: Session, admin: AdminUser) -> list[str]:
    if admin.role == AdminRole.OWNER:
        return list(BASELINE_ADMIN_PERMISSIONS)

    return list(
        db.scalars(
            select(AdminPermission.permission)
            .where(AdminPermission.admin_user_id == admin.id)
            .order_by(AdminPermission.permission)
        ).all()
    )


def data(db: Session, admin: AdminUser) -> AdminData:
    return AdminData(
        id=admin.id,
        username=admin.username,
        role=admin.role.name,
        is_active=admin.is_active,
        permissions=_permissions_for_admin(db, admin),
        created_at=admin.created_at,
    )


def _require_owner_password(
    *,
    db: Session,
    owner: AdminUser,
    owner_password: str,
    request: Request,
) -> None:
    if verify_sensitive_action_password(
        db=db,
        admin=owner,
        password=owner_password,
        ip_address=request.client.host if request.client else None,
    ):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Konfirmasi password OWNER gagal.",
    )


@router.get("", response_model=ApiResponse[list[AdminData]])
def list_admins(
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    rows = db.scalars(select(AdminUser).order_by(AdminUser.id)).all()
    return ApiResponse(data=[data(db, admin) for admin in rows])


@router.post("", response_model=ApiResponse[AdminData], status_code=status.HTTP_201_CREATED)
def create_admin(
    p: AdminCreate,
    request: Request,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    _require_owner_password(
        db=db,
        owner=owner,
        owner_password=p.owner_password,
        request=request,
    )

    admin = AdminUser(
        username=p.username.strip(),
        password_hash=hash_password(p.password),
        role=AdminRole.ADMIN,
        is_active=True,
    )
    try:
        db.add(admin)
        db.flush()
        for permission in BASELINE_ADMIN_PERMISSIONS:
            db.add(
                AdminPermission(
                    admin_user_id=admin.id,
                    permission=permission,
                )
            )
        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action="admin.create",
                resource_type="admin_user",
                resource_id=str(admin.id),
                description=f"ADMIN dibuat: {admin.username}",
            )
        )
        db.commit()
        db.refresh(admin)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Username sudah digunakan.")

    return ApiResponse(data=data(db, admin))


@router.patch("/{admin_id}/permissions", response_model=ApiResponse[AdminData])
def update_admin_permissions(
    admin_id: int,
    p: AdminPermissionUpdate,
    request: Request,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    # Re-authentication intentionally happens before target lookup to preserve
    # the WEB-AUTH-02 anti-probing contract for this new sensitive mutation.
    _require_owner_password(
        db=db,
        owner=owner,
        owner_password=p.owner_password,
        request=request,
    )

    admin = db.get(AdminUser, admin_id)
    if not admin:
        raise HTTPException(404, "Admin tidak ditemukan.")
    if admin.role != AdminRole.ADMIN:
        raise HTTPException(400, "Permission OWNER tidak dapat diubah.")

    desired_permissions = sorted(set(p.permissions))
    db.execute(
        delete(AdminPermission).where(
            AdminPermission.admin_user_id == admin.id
        )
    )
    for permission in desired_permissions:
        db.add(
            AdminPermission(
                admin_user_id=admin.id,
                permission=permission,
            )
        )

    permission_text = ", ".join(desired_permissions) or "tanpa grant pilot"
    db.add(
        AuditLog(
            admin_user_id=owner.id,
            action="admin.permissions.update",
            resource_type="admin_user",
            resource_id=str(admin.id),
            description=(
                f"Permission ADMIN diubah: {admin.username} -> {permission_text}"
            ),
        )
    )
    db.commit()
    db.refresh(admin)
    return ApiResponse(data=data(db, admin))


@router.patch("/{admin_id}", response_model=ApiResponse[AdminData])
def update_admin(
    admin_id: int,
    p: AdminUpdate,
    request: Request,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    # Re-authenticate before target lookup so a stolen OWNER session cannot use
    # this endpoint to probe admin identifiers without proving the password.
    _require_owner_password(
        db=db,
        owner=owner,
        owner_password=p.owner_password,
        request=request,
    )

    admin = db.get(AdminUser, admin_id)
    if not admin:
        raise HTTPException(404, "Admin tidak ditemukan.")
    if admin.role != AdminRole.ADMIN:
        raise HTTPException(400, "Akun OWNER tidak dapat diubah dari endpoint ini.")

    admin.is_active = p.is_active
    if not p.is_active:
        # Keep the ORM identity map consistent with the persisted revocation.
        # This is also easier to reason about than a bulk UPDATE for a security
        # mutation: every currently non-revoked session is explicitly marked.
        now = datetime.now(timezone.utc)
        active_sessions = db.scalars(
            select(AdminSession).where(
                AdminSession.admin_user_id == admin.id,
                AdminSession.revoked_at.is_(None),
            )
        ).all()
        for admin_session in active_sessions:
            admin_session.revoked_at = now

    db.add(
        AuditLog(
            admin_user_id=owner.id,
            action="admin.update",
            resource_type="admin_user",
            resource_id=str(admin.id),
            description=f"Status ADMIN diubah: {admin.username}",
        )
    )
    db.commit()
    db.refresh(admin)
    return ApiResponse(data=data(db, admin))
