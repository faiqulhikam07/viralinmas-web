from __future__ import annotations

import hashlib
from dataclasses import dataclass
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    CommerceOrder,
    CommercePayment,
    CommercePaymentStatus,
    Customer,
    Product,
    ProductOffer,
    ProductPlan,
)
from app.services import commerce_order_service as order_service
from app.services import commerce_payment_service as payment_service
from app.services.commerce_order_service import OrderConflictError, OrderNotFoundError
from app.services.commerce_payment_providers import PaymentProvider
from app.services.commerce_payment_service import PaymentConflictError, PaymentNotFoundError
from app.services.doku_checkout_sandbox_adapter import (
    DOKU_CHECKOUT_SANDBOX_HOSTS,
    DOKU_PROVIDER_CODE,
)


class PublicCheckoutNotFoundError(Exception):
    pass


class PublicCheckoutConflictError(Exception):
    pass


class PublicCheckoutUnavailableError(Exception):
    pass


@dataclass(frozen=True)
class PublicCheckoutResult:
    order: CommerceOrder
    payment: CommercePayment
    replayed: bool


def _scoped_request_id(customer_id: int, request_id: str, suffix: str) -> str:
    digest = hashlib.sha256(request_id.strip().encode("utf-8")).hexdigest()[:40]
    return f"public-checkout:{customer_id}:{digest}:{suffix}"


def _public_offer(db: Session, *, product_slug: str, offer_slug: str):
    return db.execute(
        select(Product, ProductPlan, ProductOffer)
        .join(ProductPlan, ProductPlan.product_id == Product.id)
        .join(ProductOffer, ProductOffer.plan_id == ProductPlan.id)
        .where(
            Product.slug == product_slug,
            Product.is_active.is_(True),
            ProductPlan.is_active.is_(True),
            ProductOffer.slug == offer_slug,
            ProductOffer.is_active.is_(True),
        )
    ).one_or_none()


def _validated_checkout_url(provider_code: str, value: str | None) -> str:
    checkout_url = (value or "").strip()
    try:
        parsed = urlsplit(checkout_url)
        port = parsed.port
    except ValueError:
        raise PublicCheckoutUnavailableError("Provider mengembalikan hasil tidak valid.") from None
    if (
        provider_code != DOKU_PROVIDER_CODE
        or parsed.scheme != "https"
        or parsed.hostname not in DOKU_CHECKOUT_SANDBOX_HOSTS
        or port not in (None, 443)
        or parsed.username
        or parsed.password
    ):
        raise PublicCheckoutUnavailableError("Provider mengembalikan hasil tidak valid.")
    return checkout_url


def safe_checkout_url(payment: CommercePayment) -> str | None:
    if payment.status not in {
        CommercePaymentStatus.INITIATED,
        CommercePaymentStatus.PENDING,
    }:
        return None
    try:
        return _validated_checkout_url(payment.provider_code, payment.checkout_url)
    except PublicCheckoutUnavailableError:
        return None


def create_public_checkout(
    db: Session,
    *,
    customer: Customer,
    product_slug: str,
    offer_slug: str,
    request_id: str,
    provider: PaymentProvider,
) -> PublicCheckoutResult:
    """Create order + payment as one server-priced, idempotent transaction."""
    order_request_id = _scoped_request_id(customer.id, request_id, "order")
    payment_request_id = _scoped_request_id(customer.id, request_id, "payment")

    try:
        selected = _public_offer(
            db,
            product_slug=product_slug.strip(),
            offer_slug=offer_slug.strip(),
        )
        if selected is None:
            raise PublicCheckoutNotFoundError("Produk atau offer tidak tersedia.")
        product, plan, offer = selected
        if (
            not isinstance(offer.price, int)
            or isinstance(offer.price, bool)
            or offer.price <= 0
        ):
            raise PublicCheckoutConflictError("Harga offer belum valid.")

        order, order_replayed = order_service.create_order(
            db=db,
            owner=None,
            customer_id=customer.id,
            request_id=order_request_id,
            items=[
                {
                    "product_id": product.id,
                    "plan_id": plan.id,
                    "offer_id": offer.id,
                    "quantity": 1,
                    "unit_amount": offer.price,
                }
            ],
            commit=False,
        )
        if order.status.value == "DRAFT":
            order, _ = order_service.submit_order(
                db=db,
                owner=None,
                order=order,
                commit=False,
            )
        elif order.status.value not in {"AWAITING_PAYMENT", "PAID"}:
            raise PublicCheckoutConflictError("Checkout tidak lagi dapat digunakan.")
        payment, payment_replayed = payment_service.prepare_payment(
            db=db,
            owner=None,
            order=order,
            request_id=payment_request_id,
            provider_code=provider.provider_code,
            provider=provider,
            commit=False,
        )
        if (
            payment.provider_code != DOKU_PROVIDER_CODE
            or payment.provider_payment_id != payment.payment_reference
        ):
            raise PublicCheckoutUnavailableError(
                "Provider mengembalikan hasil tidak valid."
            )
        checkout_url = _validated_checkout_url(
            payment.provider_code,
            payment.checkout_url,
        )
        payment.checkout_url = checkout_url
        db.commit()
        db.refresh(order)
        db.refresh(payment)
        return PublicCheckoutResult(
            order=order,
            payment=payment,
            replayed=order_replayed or payment_replayed,
        )
    except PublicCheckoutNotFoundError:
        db.rollback()
        raise
    except (OrderNotFoundError,):
        db.rollback()
        raise PublicCheckoutNotFoundError("Produk atau customer tidak tersedia.") from None
    except (OrderConflictError, PaymentConflictError, PaymentNotFoundError) as exc:
        db.rollback()
        raise PublicCheckoutConflictError(str(exc)) from None
    except PublicCheckoutConflictError:
        db.rollback()
        raise
    except PublicCheckoutUnavailableError:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise PublicCheckoutUnavailableError("Checkout provider tidak tersedia.") from None


def get_customer_checkout(
    db: Session,
    *,
    customer_id: int,
    order_reference: str,
) -> PublicCheckoutResult | None:
    order = order_service.get_customer_order_by_reference(
        db,
        customer_id=customer_id,
        order_reference=order_reference,
    )
    if order is None:
        return None
    payment = db.scalar(
        select(CommercePayment)
        .where(CommercePayment.order_id == order.id)
        .order_by(CommercePayment.id.desc())
    )
    if payment is None:
        return None
    return PublicCheckoutResult(order=order, payment=payment, replayed=False)
