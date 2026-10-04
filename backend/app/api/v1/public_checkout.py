from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.customer_session import get_current_customer
from app.core.config import settings
from app.db.session import get_db
from app.models import Customer
from app.schemas.common import ApiResponse
from app.schemas.public_checkout import (
    PublicCheckoutCreate,
    PublicCheckoutData,
    PublicCheckoutItemData,
)
from app.services.commerce_payment_providers import (
    PaymentProvider,
    get_payment_provider,
    registered_provider_codes,
)
from app.services.public_checkout_service import (
    PublicCheckoutConflictError,
    PublicCheckoutNotFoundError,
    PublicCheckoutResult,
    PublicCheckoutUnavailableError,
    create_public_checkout,
    get_customer_checkout,
    safe_checkout_url,
)
from app.services.commerce_order_service import get_order_items


router = APIRouter(prefix="/checkout", tags=["public-checkout"])


def get_checkout_provider() -> PaymentProvider:
    provider_code = (settings.commerce_payment_gateway_provider or "").strip()
    if not settings.commerce_payment_gateway_enabled:
        raise HTTPException(status_code=503, detail="Checkout belum tersedia.")
    if not settings.commerce_payment_gateway_sandbox_mode:
        raise HTTPException(status_code=503, detail="Checkout belum tersedia.")
    if not provider_code:
        raise HTTPException(status_code=503, detail="Checkout belum tersedia.")
    selected = get_payment_provider(provider_code)
    if selected is None:
        raise HTTPException(status_code=503, detail="Checkout belum tersedia.")
    return selected


def _checkout_data(db: Session, result: PublicCheckoutResult) -> PublicCheckoutData:
    items = get_order_items(db, result.order.id)
    if len(items) != 1:
        raise HTTPException(status_code=503, detail="Data checkout tidak valid.")
    item = items[0]
    payment = result.payment
    payable_amount = payment.payable_amount if payment.payable_amount is not None else payment.amount
    return PublicCheckoutData(
        order_reference=result.order.order_reference,
        order_status=result.order.status,
        payment_reference=payment.payment_reference,
        payment_status=payment.status,
        provider_code=payment.provider_code,
        currency=payment.currency,
        total_amount=payment.amount,
        payable_amount=payable_amount,
        checkout_url=safe_checkout_url(payment),
        qr_payload=payment.qr_payload,
        expires_at=payment.expires_at,
        paid_at=payment.paid_at,
        item=PublicCheckoutItemData(
            product_slug=item.product_slug,
            plan_slug=item.plan_slug,
            offer_slug=item.offer_slug,
            product_name=item.product_name,
            plan_name=item.plan_name,
            offer_name=item.offer_name,
            offer_type=item.offer_type,
            duration_days=item.duration_days,
            quantity=item.quantity,
            unit_amount=item.unit_amount,
            line_total=item.line_total,
        ),
        replayed=result.replayed,
    )


@router.post(
    "",
    response_model=ApiResponse[PublicCheckoutData],
    status_code=status.HTTP_201_CREATED,
)
def initiate_checkout(
    payload: PublicCheckoutCreate,
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
    provider: PaymentProvider = Depends(get_checkout_provider),
) -> ApiResponse[PublicCheckoutData]:
    try:
        result = create_public_checkout(
            db,
            customer=customer,
            product_slug=payload.product_slug,
            offer_slug=payload.offer_slug,
            request_id=payload.request_id,
            provider=provider,
        )
    except PublicCheckoutNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None
    except PublicCheckoutConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except PublicCheckoutUnavailableError:
        raise HTTPException(status_code=502, detail="Checkout provider tidak tersedia.") from None
    return ApiResponse(data=_checkout_data(db, result))


@router.get(
    "/{order_reference}",
    response_model=ApiResponse[PublicCheckoutData],
)
def checkout_status(
    order_reference: str,
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
) -> ApiResponse[PublicCheckoutData]:
    result = get_customer_checkout(
        db,
        customer_id=customer.id,
        order_reference=order_reference,
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Checkout tidak ditemukan.")
    return ApiResponse(data=_checkout_data(db, result))
