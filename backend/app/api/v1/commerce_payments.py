from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.rbac import require_admin_or_owner
from app.db.session import get_db
from app.models import AdminUser, CommerceOrder, CommercePaymentStatus
from app.schemas.common import ApiResponse
from app.schemas.commerce_payment import PaymentData
from app.services import commerce_payment_service as service


router = APIRouter(
    prefix="/commerce/payments",
    tags=["commerce-payments"],
)


def _payment_data(db: Session, payment) -> PaymentData:
    order = db.get(CommerceOrder, payment.order_id)
    return PaymentData(
        id=payment.id,
        payment_reference=payment.payment_reference,
        order_id=payment.order_id,
        order_reference=order.order_reference if order is not None else "",
        provider_code=payment.provider_code,
        provider_payment_id=payment.provider_payment_id,
        amount=payment.amount,
        currency=payment.currency,
        status=payment.status,
        expires_at=payment.expires_at,
        paid_at=payment.paid_at,
        cancelled_at=payment.cancelled_at,
        created_at=payment.created_at,
        updated_at=payment.updated_at,
    )


@router.get(
    "",
    response_model=ApiResponse[list[PaymentData]],
)
def list_payments(
    order_id: int | None = Query(default=None, gt=0),
    status: CommercePaymentStatus | None = Query(default=None),
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
):
    return ApiResponse(
        data=[
            _payment_data(db, payment)
            for payment in service.list_payments(
                db, order_id=order_id, status=status
            )
        ]
    )


@router.get(
    "/{payment_reference}",
    response_model=ApiResponse[PaymentData],
)
def get_payment(
    payment_reference: str,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
):
    payment = service.get_payment_by_reference(db, payment_reference)
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment tidak ditemukan.")
    return ApiResponse(data=_payment_data(db, payment))


# NOTE (P05): read-only API on purpose. Payment prepare lives in
# commerce_payment_service only (OWNER service call, covered by tests);
# there is intentionally NO POST/PUT/PATCH/DELETE here, NO mark-paid
# endpoint, NO webhook, and NO public checkout.
