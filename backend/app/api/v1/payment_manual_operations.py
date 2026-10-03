from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.rbac import require_owner
from app.auth.reauth import require_fresh_owner_password
from app.db.session import get_db
from app.models import AdminUser
from app.schemas.common import ApiResponse
from app.schemas.payment import ManualClaimData, PaymentTransactionData
from app.schemas.payment_manual_operations import (
    ManualClaimCreateRequest,
    ManualClaimCreateResult,
    ManualClaimRedeemRequest,
    ManualClaimRedeemResult,
    ManualSaleRequest,
    ManualSaleResult,
)
from app.schemas.payment_transaction_decision import PaymentTransactionDecisionAction
from app.services.payment_manual_operations_service import (
    PaymentManualOperationConflictError,
    PaymentManualOperationNotFoundError,
    create_manual_claim,
    create_manual_sale,
    redeem_manual_claim,
)
from app.services.payment_transaction_decision_service import (
    PaymentTransactionDecisionConflictError,
    serialize_decision_action,
)


router = APIRouter(prefix="/payment", tags=["payment-manual-operations"])


def _transaction_data(row) -> PaymentTransactionData:
    return PaymentTransactionData(
        id=row.id,
        user_id=row.user_id,
        package_type=row.package_type,
        package_label=row.package_label,
        harga_bayar=row.harga_bayar,
        promo_used=row.promo_used,
        status=row.status,
        created_at=row.created_at,
        transaction_code=row.transaction_code,
        source=row.source,
        created_by=row.created_by,
    )


def _claim_data(row) -> ManualClaimData:
    return ManualClaimData(
        claim_code=row.claim_code,
        package_id=row.package_id,
        package_name_snapshot=row.package_name_snapshot,
        amount=row.amount,
        owner_id=row.owner_id,
        customer_note=row.customer_note,
        status=row.status,
        claimed_user_id=row.claimed_user_id,
        transaction_code=row.transaction_code,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _raise_http_error(exc: Exception) -> None:
    if isinstance(exc, PaymentManualOperationNotFoundError):
        raise HTTPException(status_code=404, detail=str(exc))
    raise HTTPException(status_code=409, detail=str(exc))



@router.post(
    "/manual-sales",
    response_model=ApiResponse[ManualSaleResult],
    status_code=status.HTTP_202_ACCEPTED,
)
def execute_manual_sale(
    payload: ManualSaleRequest,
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
        result = create_manual_sale(db=db, owner=owner, payload=payload)
    except (
        PaymentManualOperationNotFoundError,
        PaymentManualOperationConflictError,
        PaymentTransactionDecisionConflictError,
    ) as exc:
        _raise_http_error(exc)
    return ApiResponse(
        data=ManualSaleResult(
            request_id=result.request_id,
            replayed=result.replayed,
            transaction=_transaction_data(result.transaction),
            action=PaymentTransactionDecisionAction(
                **serialize_decision_action(result.action)
            ),
        ),
        meta={"worker_gated": True, "telegram_api_called": False},
    )


@router.post(
    "/manual-claims",
    response_model=ApiResponse[ManualClaimCreateResult],
    status_code=status.HTTP_201_CREATED,
)
def add_manual_claim(
    payload: ManualClaimCreateRequest,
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
        result = create_manual_claim(db=db, owner=owner, payload=payload)
    except (
        PaymentManualOperationNotFoundError,
        PaymentManualOperationConflictError,
    ) as exc:
        _raise_http_error(exc)
    return ApiResponse(
        data=ManualClaimCreateResult(
            request_id=result.request_id,
            replayed=result.replayed,
            claim=_claim_data(result.claim),
        ),
        meta={"telegram_api_called": False},
    )


@router.post(
    "/manual-claims/{claim_code}/redeem",
    response_model=ApiResponse[ManualClaimRedeemResult],
    status_code=status.HTTP_202_ACCEPTED,
)
def redeem_manual_claim_for_user(
    claim_code: str,
    payload: ManualClaimRedeemRequest,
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
        result = redeem_manual_claim(
            db=db,
            owner=owner,
            claim_code=claim_code,
            payload=payload,
        )
    except (
        PaymentManualOperationNotFoundError,
        PaymentManualOperationConflictError,
        PaymentTransactionDecisionConflictError,
    ) as exc:
        _raise_http_error(exc)
    assert result.claim is not None
    return ApiResponse(
        data=ManualClaimRedeemResult(
            request_id=result.request_id,
            replayed=result.replayed,
            claim=_claim_data(result.claim),
            transaction=_transaction_data(result.transaction),
            action=PaymentTransactionDecisionAction(
                **serialize_decision_action(result.action)
            ),
        ),
        meta={"worker_gated": True, "telegram_api_called": False},
    )
