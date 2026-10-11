from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.customer_session import get_current_customer
from app.core.config import settings
from app.db.session import get_db
from app.models import Customer
from app.schemas.common import ApiResponse
from app.schemas.public_checkout import (
    PublicCheckoutCreate,
    ManualCheckoutCreate,
    PublicCheckoutData,
    PublicCheckoutItemData,
)
from app.services.commerce_payment_providers import PaymentProvider
from app.services.doku_checkout_sandbox_adapter import (
    DOKU_PROVIDER_CODE,
    DOKUCheckoutSandboxAdapter,
    HttpxDOKUTransport,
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
from app.services.commerce_manual_payment_service import (
    ManualPaymentConflict, create_manual_checkout, manual_record, _instructions,
)


router = APIRouter(prefix="/checkout", tags=["public-checkout"])


@router.get("/manual-methods", response_model=ApiResponse[dict])
def available_manual_methods(
    product_slug: str, offer_slug: str,
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    # Public response contains methods only, never destinations or credentials.
    from app.services.public_checkout_service import _public_offer
    selected = _public_offer(db, product_slug=product_slug, offer_slug=offer_slug)
    if selected is None or not isinstance(selected[2].price, int) or selected[2].price <= 0:
        return ApiResponse(data={"methods": []})
    methods = []
    for method in ("QRIS", "DANA"):
        try:
            _instructions(db, method, product_slug, offer_slug)
            methods.append(method)
        except ManualPaymentConflict:
            pass
    return ApiResponse(data={"methods": methods})


def get_checkout_provider() -> PaymentProvider:
    provider_code = (settings.commerce_payment_gateway_provider or "").strip()
    if (
        not settings.commerce_payment_gateway_enabled
        or not settings.commerce_payment_gateway_sandbox_mode
    ):
        raise HTTPException(status_code=503, detail="Checkout belum tersedia.")
    if provider_code != DOKU_PROVIDER_CODE:
        raise HTTPException(status_code=503, detail="Checkout belum tersedia.")
    try:
        return DOKUCheckoutSandboxAdapter.from_settings(
            settings,
            HttpxDOKUTransport(),
        )
    except Exception:
        raise HTTPException(status_code=503, detail="Checkout belum tersedia.") from None


def _checkout_data(db: Session, result: PublicCheckoutResult) -> PublicCheckoutData:
    items = get_order_items(db, result.order.id)
    if len(items) != 1:
        raise HTTPException(status_code=503, detail="Data checkout tidak valid.")
    item = items[0]
    manual = (manual_record(db, result.payment.id)
              if result.payment.provider_code.startswith("MANUAL_") else None)
    return PublicCheckoutData(
        order_reference=result.order.order_reference,
        order_status=result.order.status,
        payment_reference=result.payment.payment_reference,
        payment_status=result.payment.status,
        provider_code=result.payment.provider_code,
        currency=result.payment.currency,
        total_amount=result.payment.amount,
        checkout_url=safe_checkout_url(result.payment),
        expires_at=result.payment.expires_at,
        paid_at=result.payment.paid_at,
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
        manual_instructions=manual.instructions if manual else None,
        manual_qris_image_url=manual.qris_image_url if manual else None,
        manual_review_status=manual.review_status if manual else None,
    )


@router.post("/manual", response_model=ApiResponse[PublicCheckoutData], status_code=201)
def initiate_manual_checkout(
    payload: ManualCheckoutCreate,
    db: Session = Depends(get_db),
    customer: Customer = Depends(get_current_customer),
) -> ApiResponse[PublicCheckoutData]:
    try:
        result = create_manual_checkout(
            db, customer=customer, product_slug=payload.product_slug,
            offer_slug=payload.offer_slug, request_id=payload.request_id,
            method=payload.method,
        )
    except PublicCheckoutNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None
    except (ManualPaymentConflict, PublicCheckoutConflictError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return ApiResponse(data=_checkout_data(db, result))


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