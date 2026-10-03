from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.rbac import require_owner
from app.auth.reauth import require_fresh_owner_password
from app.db.session import get_db
from app.models import AdminUser, RejoinPending
from app.schemas.common import ApiResponse
from app.schemas.rejoin_pending import (
    RejoinPendingActionResult,
    RejoinPendingApproveRequest,
    RejoinPendingDetailData,
    RejoinPendingItem,
    RejoinPendingListData,
    RejoinPendingRejectRequest,
)
from app.services.rejoin_pending_service import (
    RejoinPendingConflictError,
    RejoinPendingNotFoundError,
    _parse_data,
    approve_rejoin,
    build_detail_context,
    load_rejoin_request,
    reject_rejoin,
)


router = APIRouter(
    prefix="/payment/rejoin",
    tags=["payment-rejoin"],
)


def serialize_item(record: RejoinPending) -> RejoinPendingItem:
    return RejoinPendingItem(
        user_id=record.user_id,
        data=_parse_data(record.data),
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def _get_effective_status(data: dict[str, Any]) -> str:
    """Get effective status, treating missing status as 'pending' for Bot-shaped rows."""
    return data.get("status", "pending")


def _filter_by_status(
    records: list[RejoinPending],
    status_filter: str | None,
) -> list[RejoinPending]:
    if status_filter is None:
        return records
    return [
        r for r in records
        if _get_effective_status(r.data or {}) == status_filter
    ]


@router.get(
    "/pending",
    response_model=ApiResponse[RejoinPendingListData],
)
def list_pending_rejoin(
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    del owner
    all_records = list(
        db.scalars(
            select(RejoinPending).order_by(
                RejoinPending.created_at.desc()
            )
        ).all()
    )
    records = _filter_by_status(all_records, "pending")

    return ApiResponse(
        data=RejoinPendingListData(
            items=[serialize_item(r) for r in records],
            total=len(records),
        )
    )


@router.get(
    "/all",
    response_model=ApiResponse[RejoinPendingListData],
)
def list_all_rejoin(
    status_filter: str | None = Query(
        default=None,
        alias="status",
    ),
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    del owner
    all_records = list(
        db.scalars(
            select(RejoinPending).order_by(
                RejoinPending.created_at.desc()
            )
        ).all()
    )
    records = _filter_by_status(all_records, status_filter)

    return ApiResponse(
        data=RejoinPendingListData(
            items=[serialize_item(r) for r in records],
            total=len(records),
        )
    )


@router.get(
    "/{user_id}",
    response_model=ApiResponse[RejoinPendingDetailData],
)
def get_rejoin_detail(
    user_id: int,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    del owner
    try:
        record = load_rejoin_request(db, user_id)
    except RejoinPendingNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"RejoinPending untuk user {user_id} tidak ditemukan.",
        )

    detail = build_detail_context(db, record)

    return ApiResponse(
        data=RejoinPendingDetailData(**detail)
    )



@router.post(
    "/{user_id}/approve",
    response_model=ApiResponse[RejoinPendingActionResult],
    status_code=status.HTTP_200_OK,
)
def approve_rejoin_request(
    user_id: int,
    payload: RejoinPendingApproveRequest,
    request: Request,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )
    try:
        result = approve_rejoin(db, owner=owner, user_id=user_id)
        return ApiResponse(
            data=RejoinPendingActionResult(**result),
        )
    except RejoinPendingNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"RejoinPending untuk user {user_id} tidak ditemukan.",
        )
    except RejoinPendingConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )


@router.post(
    "/{user_id}/reject",
    response_model=ApiResponse[RejoinPendingActionResult],
    status_code=status.HTTP_200_OK,
)
def reject_rejoin_request(
    user_id: int,
    payload: RejoinPendingRejectRequest,
    request: Request,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )
    try:
        result = reject_rejoin(
            db, owner=owner, user_id=user_id, reason=payload.reason,
        )
        return ApiResponse(
            data=RejoinPendingActionResult(**result),
        )
    except RejoinPendingNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"RejoinPending untuk user {user_id} tidak ditemukan.",
        )
    except RejoinPendingConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )
