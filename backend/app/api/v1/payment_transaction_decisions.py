from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.rbac import require_admin_or_owner, require_owner
from app.auth.reauth import require_fresh_owner_password
from app.db.session import get_db
from app.models import AdminUser
from app.schemas.common import ApiResponse
from app.schemas.payment_transaction_decision import (
    PaymentTransactionApproveRequest,
    PaymentTransactionDecisionAction,
    PaymentTransactionDecisionReadiness,
    PaymentTransactionRejectRequest,
)
from app.services.payment_transaction_decision_service import (
    PaymentTransactionDecisionConflictError,
    PaymentTransactionDecisionNotFoundError,
    build_readiness,
    load_context,
    queue_transaction_decision,
    serialize_decision_action,
)

router = APIRouter(prefix="/payment/transactions", tags=["payment-transaction-decisions"])


@router.get(
    "/{transaction_id}/decision-readiness",
    response_model=ApiResponse[PaymentTransactionDecisionReadiness],
)
def transaction_decision_readiness(
    transaction_id: int,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_admin_or_owner),
):
    del admin
    try:
        return ApiResponse(data=PaymentTransactionDecisionReadiness(**build_readiness(load_context(db, transaction_id))))
    except PaymentTransactionDecisionNotFoundError:
        raise HTTPException(status_code=404, detail="Transaksi tidak ditemukan.")



@router.post(
    "/{transaction_id}/approve",
    response_model=ApiResponse[PaymentTransactionDecisionAction],
    status_code=status.HTTP_202_ACCEPTED,
)
def queue_transaction_approve(
    transaction_id: int,
    payload: PaymentTransactionApproveRequest,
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
        action = queue_transaction_decision(
            db=db, owner=owner, transaction_id=transaction_id, decision="approve"
        )
        return ApiResponse(
            data=PaymentTransactionDecisionAction(**serialize_decision_action(action)),
            meta={
                "worker_gated": True,
                "execution_enabled": bool(action.payload.get("execution_enabled", False)),
                "message": (
                    "Approval diantrikan ke transaction worker. "
                    "Pada development worker live tetap terkunci; production memerlukan explicit execution gates."
                ),
            },
        )
    except PaymentTransactionDecisionNotFoundError:
        db.rollback()
        raise HTTPException(status_code=404, detail="Transaksi tidak ditemukan.")
    except PaymentTransactionDecisionConflictError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc))


@router.post(
    "/{transaction_id}/reject",
    response_model=ApiResponse[PaymentTransactionDecisionAction],
    status_code=status.HTTP_202_ACCEPTED,
)
def queue_transaction_reject(
    transaction_id: int,
    payload: PaymentTransactionRejectRequest,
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
        action = queue_transaction_decision(
            db=db,
            owner=owner,
            transaction_id=transaction_id,
            decision="reject",
            reason=payload.reason,
        )
        return ApiResponse(
            data=PaymentTransactionDecisionAction(**serialize_decision_action(action)),
            meta={
                "worker_gated": True,
                "execution_enabled": bool(action.payload.get("execution_enabled", False)),
                "message": (
                    "Rejection diantrikan ke transaction worker. "
                    "Pada development worker live tetap terkunci; production memerlukan explicit execution gates."
                ),
            },
        )
    except PaymentTransactionDecisionNotFoundError:
        db.rollback()
        raise HTTPException(status_code=404, detail="Transaksi tidak ditemukan.")
    except PaymentTransactionDecisionConflictError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc))
