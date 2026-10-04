from datetime import datetime, timezone
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    ACTIVE_PAYMENT_STATUSES,
    UNASSIGNED_PROVIDER_CODE,
    AdminUser,
    AuditLog,
    CommerceOrder,
    CommerceOrderStatus,
    CommercePayment,
    CommercePaymentStatus,
)
from app.services.commerce_payment_providers import (
    PaymentProvider,
    PaymentProviderRequest,
    get_payment_provider,
)


class PaymentNotFoundError(Exception):
    pass


class PaymentConflictError(Exception):
    pass


def _stable_reference(request_id: str) -> str:
    digest = sha256(request_id.encode("utf-8")).hexdigest().upper()
    return f"PAY-{digest[:20]}"


def _audit(
    db: Session,
    *,
    owner: AdminUser | None,
    action: str,
    payment: CommercePayment,
    details: dict,
) -> None:
    db.add(
        AuditLog(
            admin_user_id=owner.id if owner is not None else None,
            action=action,
            resource_type="commerce_payment",
            resource_id=payment.payment_reference,
            description=f"Commerce payment {action.split('.')[-1]}: {payment.payment_reference}",
            details=details,
        )
    )


def _active_for_order(
    db: Session, order_id: int, *, exclude_id: int | None = None
) -> CommercePayment | None:
    query = select(CommercePayment).where(
        CommercePayment.order_id == order_id,
        CommercePayment.status.in_(ACTIVE_PAYMENT_STATUSES),
    )
    if exclude_id is not None:
        query = query.where(CommercePayment.id != exclude_id)
    return db.scalar(query)


def list_payments(
    db: Session,
    *,
    order_id: int | None = None,
    status: CommercePaymentStatus | None = None,
) -> list[CommercePayment]:
    query = select(CommercePayment).order_by(CommercePayment.id.desc())
    if order_id is not None:
        query = query.where(CommercePayment.order_id == order_id)
    if status is not None:
        query = query.where(CommercePayment.status == status)
    return list(db.scalars(query).all())


def get_payment(db: Session, payment_id: int) -> CommercePayment | None:
    return db.get(CommercePayment, payment_id)


def get_payment_by_reference(
    db: Session, reference: str
) -> CommercePayment | None:
    return db.scalar(
        select(CommercePayment).where(
            CommercePayment.payment_reference == reference
        )
    )


def list_customer_payments(
    db: Session,
    *,
    customer_id: int,
    status: CommercePaymentStatus | None = None,
    order_reference: str | None = None,
) -> list[CommercePayment]:
    query = (
        select(CommercePayment)
        .join(CommerceOrder, CommercePayment.order_id == CommerceOrder.id)
        .where(CommerceOrder.customer_id == customer_id)
        .order_by(CommercePayment.id.desc())
    )
    if status is not None:
        query = query.where(CommercePayment.status == status)
    if order_reference is not None:
        query = query.where(CommerceOrder.order_reference == order_reference)
    return list(db.scalars(query).all())


def get_customer_payment_by_reference(
    db: Session,
    *,
    customer_id: int,
    payment_reference: str,
) -> CommercePayment | None:
    return db.scalar(
        select(CommercePayment)
        .join(CommerceOrder, CommercePayment.order_id == CommerceOrder.id)
        .where(
            CommerceOrder.customer_id == customer_id,
            CommercePayment.payment_reference == payment_reference,
        )
    )


def prepare_payment(
    *,
    db: Session,
    owner: AdminUser | None,
    order: CommerceOrder,
    request_id: str,
    provider_code: str | None = None,
    expires_at: datetime | None = None,
    provider: PaymentProvider | None = None,
    commit: bool = True,
) -> tuple[CommercePayment, bool]:
    """Prepare a payment for an AWAITING_PAYMENT order.

    Returns (payment, replayed). Same request_id replays the existing
    payment without a new audit event. Amount/currency are always copied
    server-side from the order. At most one ACTIVE (INITIATED/PENDING)
    payment may exist per order.

    When provider_code is given, the payment is attached through the
    registered provider (INITIATED -> PENDING). Without it the payment
    stays INITIATED. This function NEVER transitions anything to PAID —
    there is intentionally no mark-paid path in P05.
    """
    request_id = (request_id or "").strip()
    if not request_id:
        raise PaymentConflictError("request_id wajib diisi.")
    provider_code = (provider_code or "").strip() or None
    if provider is not None:
        direct_code = (provider.provider_code or "").strip()
        if not direct_code:
            raise PaymentConflictError("Provider terkonfigurasi tidak valid.")
        if provider_code is not None and provider_code != direct_code:
            raise PaymentConflictError("Provider terkonfigurasi tidak cocok.")
        provider_code = direct_code

    reference = _stable_reference(request_id)

    try:
        locked = db.scalar(
            select(CommerceOrder)
            .where(CommerceOrder.id == order.id)
            .with_for_update()
        )
        if locked is None:
            raise PaymentNotFoundError("Order tidak ditemukan.")

        existing = db.scalar(
            select(CommercePayment).where(
                CommercePayment.request_id == request_id
            )
        )
        if existing is not None:
            if existing.order_id != locked.id:
                raise PaymentConflictError(
                    "request_id sudah digunakan untuk order yang berbeda."
                )
            if provider_code is not None and existing.provider_code != provider_code:
                raise PaymentConflictError(
                    "request_id sudah digunakan dengan provider yang berbeda."
                )
            return existing, True

        if locked.status != CommerceOrderStatus.AWAITING_PAYMENT:
            raise PaymentConflictError(
                "Payment hanya dapat disiapkan untuk order AWAITING_PAYMENT "
                f"(status saat ini: {locked.status.value})."
            )

        active = _active_for_order(db, locked.id)
        if active is not None:
            raise PaymentConflictError(
                "Order sudah memiliki payment aktif "
                f"({active.payment_reference}); batalkan/kedaluwarsakan dulu "
                "sebelum menyiapkan payment baru."
            )

        payment = CommercePayment(
            payment_reference=reference,
            order_id=locked.id,
            request_id=request_id,
            provider_code=UNASSIGNED_PROVIDER_CODE,
            provider_payment_id=None,
            amount=locked.total_amount,
            currency=locked.currency,
            status=CommercePaymentStatus.INITIATED,
            expires_at=expires_at,
        )
        db.add(payment)
        db.flush()

        details: dict = {
            "request_id": request_id,
            "payment_reference": reference,
            "order_reference": locked.order_reference,
            "order_id": locked.id,
            "amount": locked.total_amount,
            "currency": locked.currency,
        }

        if provider_code is not None:
            selected_provider = provider or get_payment_provider(provider_code)
            if selected_provider is None:
                raise PaymentConflictError(
                    f"Provider {provider_code!r} tidak terdaftar."
                )
            result = selected_provider.request_payment(
                PaymentProviderRequest(
                    payment_reference=reference,
                    order_reference=locked.order_reference,
                    amount=locked.total_amount,
                    currency=locked.currency,
                    request_id=request_id,
                    expires_at=expires_at,
                )
            )
            if (result.status or "").upper() != "PENDING":
                raise PaymentConflictError(
                    f"Provider {provider_code!r} menolak attach "
                    f"(status: {result.status!r})."
                )
            payment.provider_code = selected_provider.provider_code
            payment.provider_payment_id = result.provider_payment_id
            payment.checkout_url = result.checkout_url
            payment.qr_payload = getattr(result, "qr_payload", None)
            payment.payable_amount = getattr(result, "payable_amount", None)
            signature = getattr(result, "signature", None)
            if signature:
                payment.provider_payload = {"signature": signature}
            payment.status = CommercePaymentStatus.PENDING
            if result.expires_at is not None:
                payment.expires_at = result.expires_at
            db.flush()
            details["provider_code"] = selected_provider.provider_code
            details["provider_payment_id"] = result.provider_payment_id
            details["provider_status"] = "PENDING"

        _audit(
            db,
            owner=owner,
            action="commerce.payment.prepare",
            payment=payment,
            details=details,
        )

        if commit:
            db.commit()
            db.refresh(payment)
        else:
            db.flush()
        return payment, False
    except (PaymentNotFoundError, PaymentConflictError):
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        existing = db.scalar(
            select(CommercePayment).where(
                CommercePayment.request_id == request_id
            )
        )
        if existing is not None and existing.order_id == order.id:
            return existing, True
        raise PaymentConflictError(
            "Payment gagal disiapkan karena konflik data."
        ) from exc
