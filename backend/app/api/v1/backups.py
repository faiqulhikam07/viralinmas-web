from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.rbac import require_owner
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.models.operations import BackupStatus
from app.schemas.backup import BackupData
from app.schemas.common import ApiResponse
from app.services.backup_service import backup_to_data, list_backups

router = APIRouter(prefix="/operations/backups", tags=["operations"])


@router.get("", response_model=ApiResponse[list[BackupData]])
def get_operations_backups(
    status: BackupStatus | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[list[BackupData]]:
    records, total = list_backups(db, status=status, limit=limit, offset=offset)
    return ApiResponse(data=[backup_to_data(r) for r in records], meta={"total": total})


@router.get("/{backup_id}", response_model=ApiResponse[BackupData])
def get_operations_backup(
    backup_id: int,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[BackupData]:
    from fastapi import HTTPException, status

    from sqlalchemy import select

    from app.models.operations import BackupRecord

    record = db.scalar(select(BackupRecord).where(BackupRecord.id == backup_id))
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Backup tidak ditemukan.",
        )
    return ApiResponse(data=backup_to_data(record))
