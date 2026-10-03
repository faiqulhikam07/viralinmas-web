from datetime import datetime, timezone
from math import ceil

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.rbac import require_owner
from app.auth.reauth import require_fresh_owner_password
from app.core.config import settings
from app.db.session import get_db
from app.models import (
    AdminUser,
    AuditLog,
    TelegramAction,
    VipPackage,
)
from app.schemas.common import ApiResponse
from app.schemas.telegram_action import (
    TelegramActionCancelRequest,
    TelegramActionData,
    TelegramActionListData,
    TelegramActionRetryRequest,
    TelegramActionSummaryData,
    TelegramTransactionRecoveryRequest,
)
from app.services.payment_transaction_worker_service import (
    PaymentTransactionWorkerError,
    recover_ambiguous_transaction_action,
)
from app.services.telegram_worker_service import (
    InvalidTelegramActionTransitionError,
    TelegramActionNotFoundError,
    retry_failed_action,
)


router = APIRouter(
    prefix="/telegram-actions",
    tags=["telegram-actions"],
)



def serialize_action(
    action: TelegramAction,
    package_name: str | None = None,
) -> TelegramActionData:
    return TelegramActionData(
        id=action.id,
        action_type=action.action_type,
        bot_key=action.bot_key,
        user_id=action.user_id,
        chat_id=action.chat_id,
        package_id=action.package_id,
        package_name=package_name,
        membership_action=(
            action.membership_action
        ),
        status=action.status,
        attempt_count=(
            action.attempt_count
        ),
        last_error=(
            action.last_error
        ),
        idempotency_key=(
            action.idempotency_key
        ),
        payload=(
            action.payload
            or {}
        ),
        result=action.result,
        created_by=(
            action.created_by
        ),
        created_at=(
            action.created_at
        ),
        processed_at=(
            action.processed_at
        ),
    )


def package_name_for_action(
    db: Session,
    action: TelegramAction,
) -> str | None:
    if (
        action.package_id
        is None
    ):
        return None

    return db.scalar(
        select(
            VipPackage.nama
        )
        .where(
            VipPackage.id
            == action.package_id
        )
    )


def count_status(
    db: Session,
    action_status: str | None = None,
) -> int:
    query = (
        select(func.count())
        .select_from(
            TelegramAction
        )
    )

    if (
        action_status
        is not None
    ):
        query = query.where(
            TelegramAction.status
            == action_status
        )

    return int(
        db.scalar(
            query
        )
        or 0
    )


@router.get(
    "/summary",
    response_model=ApiResponse[
        TelegramActionSummaryData
    ],
)
def telegram_action_summary(
    db: Session = Depends(
        get_db
    ),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    return ApiResponse(
        data=TelegramActionSummaryData(
            total=count_status(
                db
            ),
            planned=count_status(
                db,
                "planned",
            ),
            processing=count_status(
                db,
                "processing",
            ),
            completed=count_status(
                db,
                "completed",
            ),
            failed=count_status(
                db,
                "failed",
            ),
            cancelled=count_status(
                db,
                "cancelled",
            ),
        )
    )


@router.get(
    "",
    response_model=ApiResponse[
        TelegramActionListData
    ],
)
def list_telegram_actions(
    action_status: str | None = Query(
        default=None,
        alias="status",
    ),
    membership_action: str | None = None,
    user_id: int | None = None,
    page: int = Query(
        default=1,
        ge=1,
    ),
    page_size: int = Query(
        default=20,
        ge=1,
        le=100,
    ),
    db: Session = Depends(
        get_db
    ),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    filters = []

    if action_status:
        filters.append(
            TelegramAction.status
            == action_status
        )

    if membership_action:
        filters.append(
            TelegramAction.membership_action
            == membership_action
        )

    if user_id is not None:
        filters.append(
            TelegramAction.user_id
            == user_id
        )

    count_query = (
        select(func.count())
        .select_from(
            TelegramAction
        )
    )

    if filters:
        count_query = (
            count_query.where(
                *filters
            )
        )

    total = int(
        db.scalar(
            count_query
        )
        or 0
    )

    query = (
        select(
            TelegramAction,
            VipPackage.nama,
        )
        .outerjoin(
            VipPackage,
            VipPackage.id
            == TelegramAction.package_id,
        )
    )

    if filters:
        query = query.where(
            *filters
        )

    query = (
        query
        .order_by(
            TelegramAction.id.desc()
        )
        .offset(
            (page - 1)
            * page_size
        )
        .limit(
            page_size
        )
    )

    rows = db.execute(
        query
    ).all()

    items = [
        serialize_action(
            action,
            package_name,
        )
        for (
            action,
            package_name,
        )
        in rows
    ]

    total_pages = (
        ceil(
            total
            / page_size
        )
        if total > 0
        else 0
    )

    return ApiResponse(
        data=TelegramActionListData(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=(
                total_pages
            ),
        )
    )


@router.get(
    "/{action_id}",
    response_model=ApiResponse[
        TelegramActionData
    ],
)
def get_telegram_action(
    action_id: int,
    db: Session = Depends(
        get_db
    ),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    row = db.execute(
        select(
            TelegramAction,
            VipPackage.nama,
        )
        .outerjoin(
            VipPackage,
            VipPackage.id
            == TelegramAction.package_id,
        )
        .where(
            TelegramAction.id
            == action_id
        )
    ).first()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "Telegram action "
                "tidak ditemukan."
            ),
        )

    action, package_name = (
        row
    )

    return ApiResponse(
        data=serialize_action(
            action,
            package_name,
        )
    )


@router.post(
    "/{action_id}/cancel",
    response_model=ApiResponse[
        TelegramActionData
    ],
)
def cancel_telegram_action(
    action_id: int,
    payload: TelegramActionCancelRequest,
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
        action = db.scalar(
            select(
                TelegramAction
            )
            .where(
                TelegramAction.id
                == action_id
            )
            .with_for_update()
        )

        if action is None:
            raise HTTPException(
                status_code=404,
                detail=(
                    "Telegram action "
                    "tidak ditemukan."
                ),
            )

        if (
            action.status
            != "planned"
        ):
            raise HTTPException(
                status_code=(
                    status.HTTP_409_CONFLICT
                ),
                detail=(
                    "Hanya Telegram action "
                    "berstatus planned yang "
                    "dapat dibatalkan."
                ),
            )

        now = datetime.now(
            timezone.utc
        )

        clean_reason = (
            payload.reason.strip()
        )

        action.status = (
            "cancelled"
        )

        action.processed_at = (
            now
        )

        action.result = {
            "cancelled": True,
            "cancelled_by": (
                owner.id
            ),
            "reason": (
                clean_reason
            ),
            "telegram_api_called": (
                False
            ),
        }

        db.add(
            AuditLog(
                admin_user_id=(
                    owner.id
                ),
                action=(
                    "telegram_action.cancel"
                ),
                resource_type=(
                    "telegram_action"
                ),
                resource_id=str(
                    action.id
                ),
                description=(
                    "Telegram action "
                    f"{action.id} dibatalkan."
                ),
                details={
                    "telegram_action_id": (
                        action.id
                    ),
                    "action_type": (
                        action.action_type
                    ),
                    "user_id": (
                        action.user_id
                    ),
                    "package_id": (
                        action.package_id
                    ),
                    "reason": (
                        clean_reason
                    ),
                    "previous_status": (
                        "planned"
                    ),
                    "new_status": (
                        "cancelled"
                    ),
                    "telegram_api_called": (
                        False
                    ),
                },
            )
        )

        db.commit()
        db.refresh(
            action
        )

        return ApiResponse(
            data=serialize_action(
                action,
                package_name_for_action(
                    db,
                    action,
                ),
            )
        )

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


@router.post(
    "/{action_id}/retry",
    response_model=ApiResponse[
        TelegramActionData
    ],
)
def retry_telegram_action(
    action_id: int,
    payload: TelegramActionRetryRequest,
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
    clean_reason = (
        payload.reason.strip()
    )

    try:
        action, previous_error = (
            retry_failed_action(
                db=db,
                action_id=action_id,
                retried_by=owner.id,
                reason=clean_reason,
            )
        )

        db.add(
            AuditLog(
                admin_user_id=(
                    owner.id
                ),
                action=(
                    "telegram_action.retry"
                ),
                resource_type=(
                    "telegram_action"
                ),
                resource_id=str(
                    action.id
                ),
                description=(
                    "Telegram action "
                    f"{action.id} dikembalikan "
                    "ke planned untuk retry."
                ),
                details={
                    "telegram_action_id": (
                        action.id
                    ),
                    "action_type": (
                        action.action_type
                    ),
                    "user_id": (
                        action.user_id
                    ),
                    "package_id": (
                        action.package_id
                    ),
                    "reason": (
                        clean_reason
                    ),
                    "previous_status": (
                        "failed"
                    ),
                    "new_status": (
                        "planned"
                    ),
                    "previous_error": (
                        previous_error
                    ),
                    "attempt_count": (
                        action.attempt_count
                    ),
                    "telegram_api_called": (
                        False
                    ),
                },
            )
        )

        db.commit()
        db.refresh(
            action
        )

        return ApiResponse(
            data=serialize_action(
                action,
                package_name_for_action(
                    db,
                    action,
                ),
            )
        )

    except TelegramActionNotFoundError:
        db.rollback()

        raise HTTPException(
            status_code=404,
            detail=(
                "Telegram action "
                "tidak ditemukan."
            ),
        )

    except InvalidTelegramActionTransitionError as exc:
        db.rollback()

        raise HTTPException(
            status_code=(
                status.HTTP_409_CONFLICT
            ),
            detail=str(
                exc
            ),
        )

    except Exception:
        db.rollback()
        raise


@router.post(
    "/{action_id}/transaction-recovery",
    response_model=ApiResponse[
        TelegramActionData
    ],
)
def recover_transaction_action(
    action_id: int,
    payload: TelegramTransactionRecoveryRequest,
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
        action = (
            recover_ambiguous_transaction_action(
                db,
                action_id=action_id,
                recovered_by=owner.id,
                resolution=payload.resolution,
                reason=payload.reason,
                telegram_message_id=(
                    payload.telegram_message_id
                ),
                telegram_chat_id=(
                    payload.telegram_chat_id
                ),
                expected_environment=(
                    "staging"
                    if settings.app_env == "staging"
                    else "production"
                ),
            )
        )

        db.add(
            AuditLog(
                admin_user_id=(
                    owner.id
                ),
                action=(
                    "payment.transaction."
                    "manual_recovery"
                ),
                resource_type=(
                    "telegram_action"
                ),
                resource_id=str(
                    action.id
                ),
                description=(
                    "Transaction Telegram "
                    f"action {action.id} "
                    "manual recovery."
                ),
                details={
                    "telegram_action_id": (
                        action.id
                    ),
                    "action_type": (
                        action.action_type
                    ),
                    "user_id": (
                        action.user_id
                    ),
                    "package_id": (
                        action.package_id
                    ),
                    "resolution": (
                        payload.resolution
                    ),
                    "reason": (
                        payload.reason.strip()
                    ),
                    "new_status": (
                        "planned"
                    ),
                    "telegram_api_called": (
                        False
                    ),
                    "manual_recovery": (
                        True
                    ),
                },
            )
        )

        db.commit()

        db.refresh(
            action
        )

        return ApiResponse(
            data=serialize_action(
                action,
                package_name_for_action(
                    db,
                    action,
                ),
            )
        )

    except PaymentTransactionWorkerError as exc:
        db.rollback()

        raise HTTPException(
            status_code=(
                status.HTTP_409_CONFLICT
            ),
            detail=str(
                exc
            ),
        )

    except Exception:
        db.rollback()
        raise
