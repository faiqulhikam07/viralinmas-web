from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.rbac import require_owner
from app.auth.reauth import require_fresh_owner_password
from app.db.session import get_db
from app.models import (
    AdminUser,
    AuditLog,
    BotBlocklist,
)
from app.schemas.bot_blocklist import (
    BotBlockRequest,
    BotBlockStatusData,
    BotBlocklistData,
    BotUnblockRequest,
)
from app.schemas.common import ApiResponse
from app.services.bot_blocklist_service import (
    block_user,
    get_blocklist_record,
    unblock_user,
)


router = APIRouter(
    prefix="/bot-blocklist",
    tags=["bot-blocklist"],
)


def serialize_blocklist_record(
    record: BotBlocklist,
) -> BotBlocklistData:
    return BotBlocklistData(
        id=record.id,
        user_id=record.user_id,
        username_snapshot=(
            record.username_snapshot
        ),
        reason=record.reason,
        is_blocked=record.is_blocked,
        blocked_by=record.blocked_by,
        blocked_at=record.blocked_at,
        unblocked_by=(
            record.unblocked_by
        ),
        unblocked_at=(
            record.unblocked_at
        ),
        source=record.source,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def serialize_block_status(
    *,
    user_id: int,
    record: BotBlocklist | None,
) -> BotBlockStatusData:
    if record is None:
        return BotBlockStatusData(
            user_id=user_id,
            record_exists=False,
            is_blocked=False,
            record=None,
        )

    return BotBlockStatusData(
        user_id=user_id,
        record_exists=True,
        is_blocked=record.is_blocked,
        record=serialize_blocklist_record(
            record
        ),
    )


@router.post(
    "/block",
    response_model=ApiResponse[
        BotBlockStatusData
    ],
)
def block_bot_user(
    payload: BotBlockRequest,
    request: Request,
    db: Session = Depends(
        get_db
    ),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )
    try:
        existing = db.scalar(
            select(BotBlocklist)
            .where(
                BotBlocklist.user_id
                == payload.user_id
            )
            .with_for_update()
        )

        previous_is_blocked = (
            existing.is_blocked
            if existing is not None
            else False
        )

        previous_reason = (
            existing.reason
            if existing is not None
            else None
        )

        previous_username = (
            existing.username_snapshot
            if existing is not None
            else None
        )

        record = block_user(
            db,
            user_id=payload.user_id,
            username_snapshot=(
                payload.username
            ),
            reason=payload.reason,
            blocked_by=owner.id,
            source="web_management",
        )

        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action="bot_blocklist.block",
                resource_type="bot_blocklist",
                resource_id=str(
                    record.user_id
                ),
                description=(
                    "Telegram user "
                    f"{record.user_id} "
                    "diblokir dari Payment Bot."
                ),
                details={
                    "user_id": record.user_id,
                    "previous_is_blocked": (
                        previous_is_blocked
                    ),
                    "new_is_blocked": True,
                    "previous_username": (
                        previous_username
                    ),
                    "username_snapshot": (
                        record.username_snapshot
                    ),
                    "previous_reason": (
                        previous_reason
                    ),
                    "reason": record.reason,
                    "source": record.source,
                    "telegram_api_called": False,
                },
            )
        )

        db.commit()
        db.refresh(record)

        return ApiResponse(
            data=serialize_block_status(
                user_id=record.user_id,
                record=record,
            )
        )

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=(
                status.HTTP_409_CONFLICT
            ),
            detail=(
                "Gagal menyimpan blocklist "
                "karena konflik data."
            ),
        )

    except HTTPException:
        db.rollback()
        raise

    except ValueError as exc:
        db.rollback()

        raise HTTPException(
            status_code=(
                status.HTTP_400_BAD_REQUEST
            ),
            detail=str(exc),
        )

    except Exception:
        db.rollback()
        raise


@router.get(
    "/{user_id}",
    response_model=ApiResponse[
        BotBlockStatusData
    ],
)
def get_bot_block_status(
    user_id: int,
    db: Session = Depends(
        get_db
    ),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    if user_id <= 0:
        raise HTTPException(
            status_code=(
                status.HTTP_400_BAD_REQUEST
            ),
            detail=(
                "Telegram User ID tidak valid."
            ),
        )

    record = get_blocklist_record(
        db,
        user_id=user_id,
    )

    return ApiResponse(
        data=serialize_block_status(
            user_id=user_id,
            record=record,
        )
    )


@router.post(
    "/{user_id}/unblock",
    response_model=ApiResponse[
        BotBlockStatusData
    ],
)
def unblock_bot_user(
    user_id: int,
    payload: BotUnblockRequest,
    request: Request,
    db: Session = Depends(
        get_db
    ),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )

    if user_id <= 0:
        raise HTTPException(
            status_code=(
                status.HTTP_400_BAD_REQUEST
            ),
            detail=(
                "Telegram User ID tidak valid."
            ),
        )

    try:
        existing = db.scalar(
            select(BotBlocklist)
            .where(
                BotBlocklist.user_id
                == user_id
            )
            .with_for_update()
        )

        if existing is None:
            raise HTTPException(
                status_code=(
                    status.HTTP_404_NOT_FOUND
                ),
                detail=(
                    "User tidak mempunyai "
                    "record blocklist."
                ),
            )

        previous_is_blocked = (
            existing.is_blocked
        )

        previous_unblocked_at = (
            existing.unblocked_at
        )

        record = unblock_user(
            db,
            user_id=user_id,
            unblocked_by=owner.id,
        )

        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action="bot_blocklist.unblock",
                resource_type="bot_blocklist",
                resource_id=str(
                    record.user_id
                ),
                description=(
                    "Telegram user "
                    f"{record.user_id} "
                    "di-unblock dari Payment Bot."
                ),
                details={
                    "user_id": record.user_id,
                    "previous_is_blocked": (
                        previous_is_blocked
                    ),
                    "new_is_blocked": (
                        record.is_blocked
                    ),
                    "reason": payload.reason,
                    "previous_unblocked_at": (
                        (
                            previous_unblocked_at
                            .isoformat()
                        )
                        if previous_unblocked_at
                        is not None
                        else None
                    ),
                    "unblocked_at": (
                        (
                            record.unblocked_at
                            .isoformat()
                        )
                        if record.unblocked_at
                        is not None
                        else None
                    ),
                    "no_op": (
                        not previous_is_blocked
                    ),
                    "telegram_api_called": False,
                },
            )
        )

        db.commit()
        db.refresh(record)

        return ApiResponse(
            data=serialize_block_status(
                user_id=record.user_id,
                record=record,
            )
        )

    except HTTPException:
        db.rollback()
        raise

    except ValueError as exc:
        db.rollback()

        raise HTTPException(
            status_code=(
                status.HTTP_400_BAD_REQUEST
            ),
            detail=str(exc),
        )

    except Exception:
        db.rollback()
        raise