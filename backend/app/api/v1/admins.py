from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.password import hash_password
from app.auth.rbac import require_owner
from app.db.session import get_db
from app.models import AdminRole, AdminSession, AdminUser, AuditLog
from app.schemas.admin import AdminCreate, AdminData, AdminUpdate
from app.schemas.common import ApiResponse

router = APIRouter(prefix="/admins", tags=["admins"])

def data(a: AdminUser) -> AdminData:
    return AdminData(id=a.id, username=a.username, role=a.role.name, is_active=a.is_active, created_at=a.created_at)

@router.get("", response_model=ApiResponse[list[AdminData]])
def list_admins(db: Session=Depends(get_db), owner: AdminUser=Depends(require_owner)):
    rows=db.scalars(select(AdminUser).order_by(AdminUser.id)).all()
    return ApiResponse(data=[data(a) for a in rows])

@router.post("", response_model=ApiResponse[AdminData], status_code=status.HTTP_201_CREATED)
def create_admin(p: AdminCreate, db: Session=Depends(get_db), owner: AdminUser=Depends(require_owner)):
    a=AdminUser(username=p.username.strip(), password_hash=hash_password(p.password), role=AdminRole.ADMIN, is_active=True)
    try: db.add(a); db.commit(); db.refresh(a)
    except IntegrityError:
        db.rollback(); raise HTTPException(409, "Username sudah digunakan.")
    db.add(AuditLog(admin_user_id=owner.id, action="admin.create", resource_type="admin_user", resource_id=str(a.id), description=f"ADMIN dibuat: {a.username}"))
    db.commit()
    return ApiResponse(data=data(a))

@router.patch("/{admin_id}", response_model=ApiResponse[AdminData])
def update_admin(admin_id: int, p: AdminUpdate, db: Session=Depends(get_db), owner: AdminUser=Depends(require_owner)):
    a=db.get(AdminUser, admin_id)
    if not a: raise HTTPException(404, "Admin tidak ditemukan.")
    if a.role != AdminRole.ADMIN: raise HTTPException(400, "Akun OWNER tidak dapat diubah dari endpoint ini.")

    a.is_active=p.is_active
    if not p.is_active:
        db.execute(update(AdminSession).where(
            AdminSession.admin_user_id==a.id,
            AdminSession.revoked_at.is_(None)
        ).values(revoked_at=datetime.now(timezone.utc)))

    db.add(AuditLog(admin_user_id=owner.id, action="admin.update", resource_type="admin_user", resource_id=str(a.id), description=f"Status ADMIN diubah: {a.username}"))
    db.commit(); db.refresh(a)
    return ApiResponse(data=data(a))