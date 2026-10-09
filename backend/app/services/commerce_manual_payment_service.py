"""Manual Commerce evidence and OWNER decision; separate from Payment Bot."""
from datetime import datetime, timezone
from hashlib import sha256
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    ACTIVE_PAYMENT_STATUSES, AdminUser, AuditLog, CommerceManualPayment,
    CommerceOrder, CommerceOrderStatus, CommercePayment, CommercePaymentStatus,
    Customer,
)
from app.services import commerce_order_service as orders
from app.services import commerce_payment_service as payments
from app.services.commerce_order_service import OrderConflictError, OrderNotFoundError
from app.services.commerce_payment_service import PaymentConflictError
from app.services.commerce_entitlement_service import materialize_paid_commerce_entitlements
from app.services.commerce_order_payment_sync_service import synchronize_order_from_verified_payment
from app.services.commerce_global_payment_settings_service import method_enabled
from app.services.public_checkout_service import (
    PublicCheckoutConflictError, PublicCheckoutNotFoundError, PublicCheckoutResult,
    _public_offer, _scoped_request_id,
)

METHODS = {"QRIS": "MANUAL_QRIS", "DANA": "MANUAL_DANA"}
MAX_PROOF_BYTES = 2 * 1024 * 1024


class ManualPaymentConflict(Exception):
    pass


def manual_record(db: Session, payment_id: int) -> CommerceManualPayment | None:
    return db.scalar(select(CommerceManualPayment).where(CommerceManualPayment.payment_id == payment_id))


def _instructions(db: Session, method: str, product_slug: str, offer_slug: str) -> tuple[str, str | None]:
    if not method_enabled(db, method, lock=True):
        raise ManualPaymentConflict("Metode pembayaran manual sedang tidak tersedia.")
    allowlist = {item.strip() for item in settings.commerce_manual_allowed_offers.split(",") if item.strip()}
    if f"{product_slug}:{offer_slug}" not in allowlist:
        raise ManualPaymentConflict("Pembayaran manual belum tersedia untuk offer ini.")
    instructions = (settings.commerce_manual_qris_instructions if method == "QRIS" else settings.commerce_manual_dana_instructions).strip()
    url = settings.commerce_manual_qris_image_url.strip() if method == "QRIS" else ""
    if not instructions or (method == "QRIS" and not url):
        raise ManualPaymentConflict("Instruksi pembayaran manual belum dikonfigurasi.")
    if url:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
            raise ManualPaymentConflict("URL QRIS tidak valid.")
    return instructions, url or None


def create_manual_checkout(
    db: Session, *, customer: Customer, product_slug: str, offer_slug: str,
    request_id: str, method: str,
) -> PublicCheckoutResult:
    if method not in METHODS:
        raise ManualPaymentConflict("Metode pembayaran tidak valid.")
    instructions, image_url = _instructions(db, method, product_slug, offer_slug)
    selected = _public_offer(db, product_slug=product_slug, offer_slug=offer_slug)
    if selected is None:
        raise PublicCheckoutNotFoundError("Produk atau offer tidak tersedia.")
    product, plan, offer = selected
    if not isinstance(offer.price, int) or isinstance(offer.price, bool) or offer.price <= 0:
        raise ManualPaymentConflict("Harga offer belum valid.")
    try:
        order, order_replayed = orders.create_order(
            db=db, owner=None, customer_id=customer.id,
            request_id=_scoped_request_id(customer.id, request_id, "order"),
            items=[{"product_id": product.id, "plan_id": plan.id, "offer_id": offer.id,
                    "quantity": 1, "unit_amount": offer.price}], commit=False,
        )
        if order.status is CommerceOrderStatus.DRAFT:
            order, _ = orders.submit_order(db=db, owner=None, order=order, commit=False)
        elif order.status is not CommerceOrderStatus.AWAITING_PAYMENT:
            raise ManualPaymentConflict("Order tidak dapat dibayar ulang.")
        payment, replayed = payments.prepare_payment(
            db=db, owner=None, order=order,
            request_id=_scoped_request_id(customer.id, request_id, "payment"), commit=False,
        )
        record = manual_record(db, payment.id)
        if replayed:
            if record is None or record.method != method:
                raise ManualPaymentConflict("Request sudah digunakan untuk metode lain.")
        else:
            payment.provider_code = METHODS[method]
            payment.status = CommercePaymentStatus.PENDING
            db.add(CommerceManualPayment(
                payment_id=payment.id, method=method, instructions=instructions,
                qris_image_url=image_url, review_status="AWAITING_PROOF",
            ))
        db.commit()
        db.refresh(order)
        db.refresh(payment)
        return PublicCheckoutResult(order=order, payment=payment, replayed=order_replayed or replayed)
    except (OrderConflictError, PaymentConflictError) as exc:
        db.rollback()
        raise ManualPaymentConflict(str(exc)) from exc
    except OrderNotFoundError as exc:
        db.rollback()
        raise PublicCheckoutNotFoundError(str(exc)) from exc
    except (ManualPaymentConflict, PublicCheckoutNotFoundError):
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


def _audit(db: Session, *, action: str, payment: CommercePayment, owner: AdminUser | None, details: dict) -> None:
    db.add(AuditLog(
        admin_user_id=owner.id if owner else None, action=action,
        resource_type="commerce_payment", resource_id=payment.payment_reference,
        description=f"Commerce manual payment {action.rsplit('.', 1)[-1]}", details=details,
    ))


def _validate_proof(content: bytes, mime: str) -> None:
    if not content or len(content) > MAX_PROOF_BYTES:
        raise ManualPaymentConflict("Bukti harus berukuran 1 byte sampai 2 MB.")
    valid = (
        (mime == "image/png" and content.startswith(b"\x89PNG\r\n\x1a\n") and b"IEND" in content[-16:])
        or (mime == "image/jpeg" and content.startswith(b"\xff\xd8\xff") and content.endswith(b"\xff\xd9"))
        or (mime == "application/pdf" and content.startswith(b"%PDF-") and b"%%EOF" in content[-1024:])
    )
    if not valid:
        raise ManualPaymentConflict("Bukti harus PNG, JPEG, atau PDF yang valid.")


def submit_proof(db: Session, *, customer_id: int, reference: str, content: bytes, mime: str) -> None:
    payment = payments.get_customer_payment_by_reference(
        db, customer_id=customer_id, payment_reference=reference,
    )
    if payment is None:
        raise PublicCheckoutNotFoundError("Payment tidak ditemukan.")
    _validate_proof(content, mime)
    try:
        # Match the order -> payment -> evidence lock order used by review.
        db.scalar(select(CommerceOrder).where(CommerceOrder.id == payment.order_id)
                  .with_for_update().execution_options(populate_existing=True))
        payment = db.scalar(select(CommercePayment).where(CommercePayment.id == payment.id).with_for_update().execution_options(populate_existing=True))
        record = db.scalar(select(CommerceManualPayment).where(
            CommerceManualPayment.payment_id == payment.id).with_for_update().execution_options(populate_existing=True))
        if record is None or payment.status is not CommercePaymentStatus.PENDING or record.review_status != "AWAITING_PROOF":
            raise ManualPaymentConflict("Bukti pembayaran tidak dapat dikirim pada status ini.")
        record.proof_content = content
        record.proof_mime = mime
        record.proof_sha256 = sha256(content).hexdigest()
        record.submitted_at = datetime.now(timezone.utc)
        record.review_status = "REVIEW"
        _audit(db, action="commerce.manual.proof_submit", payment=payment, owner=None,
               details={"proof_sha256": record.proof_sha256, "mime": mime})
        db.commit()
    except Exception:
        db.rollback()
        raise


def decide(db: Session, *, reference: str, owner: AdminUser, approve: bool, reason: str) -> CommerceManualPayment:
    try:
        # Lock order first, as checkout does, then payment. PostgreSQL serializes
        # concurrent decisions before reading the latest authoritative state.
        payment_id = db.scalar(select(CommercePayment.id).where(CommercePayment.payment_reference == reference))
        if payment_id is None:
            raise PublicCheckoutNotFoundError("Payment tidak ditemukan.")
        order_id = db.scalar(select(CommercePayment.order_id).where(CommercePayment.id == payment_id))
        order = db.scalar(select(CommerceOrder).where(CommerceOrder.id == order_id).with_for_update().execution_options(populate_existing=True))
        payment = db.scalar(select(CommercePayment).where(CommercePayment.id == payment_id).with_for_update().execution_options(populate_existing=True))
        record = db.scalar(select(CommerceManualPayment).where(CommerceManualPayment.payment_id == payment_id).with_for_update().execution_options(populate_existing=True))
        if record is None:
            raise PublicCheckoutNotFoundError("Payment tidak ditemukan.")
        target = "APPROVED" if approve else "REJECTED"
        if record.review_status == target:
            return record
        if record.review_status != "REVIEW" or payment.status is not CommercePaymentStatus.PENDING or order.status is not CommerceOrderStatus.AWAITING_PAYMENT:
            raise ManualPaymentConflict("Payment tidak lagi menunggu review.")
        if approve:
            payment.status = CommercePaymentStatus.PAID
            payment.paid_at = datetime.now(timezone.utc)
            db.flush()
            canonical_order, _ = synchronize_order_from_verified_payment(db, payment=payment)
            materialize_paid_commerce_entitlements(db, order=canonical_order)
        else:
            payment.status = CommercePaymentStatus.FAILED
        record.review_status = target
        record.decision_reason = reason.strip()
        record.decided_by_id = owner.id
        record.decided_at = datetime.now(timezone.utc)
        _audit(db, action="commerce.manual.approve" if approve else "commerce.manual.reject",
               payment=payment, owner=owner, details={"decision_reason": record.decision_reason,
                                                      "proof_sha256": record.proof_sha256})
        db.commit()
        db.refresh(record)
        return record
    except Exception:
        db.rollback()
        raise
