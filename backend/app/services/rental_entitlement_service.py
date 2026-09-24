import re
from datetime import datetime, timedelta, timezone
from hashlib import sha256

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    CommerceOrder,
    CommerceOrderItem,
    CommerceOrderStatus,
    CommercePayment,
    CommercePaymentStatus,
    CommercePurchase,
    CommercePurchaseStatus,
    ProductOfferType,
    RentalEntitlement,
    RentalEntitlementStatus,
)


class RentalEntitlementConflictError(Exception):
    pass


_PUBLIC_REFERENCE_RE = re.compile(r"^RNT-[A-F0-9]{20}$")
_MAX_DURATION_DAYS = 3650


def _stable_reference(prefix: str, value: str) -> str:
    digest = sha256(value.encode("utf-8")).hexdigest().upper()
    return f"{prefix}-{digest[:20]}"


def _enum_value(value: object) -> str:
    return str(getattr(value, "value", value))


def _stored_utc(value: datetime) -> datetime:
    # SQLite drops timezone information; PostgreSQL returns aware values.
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise RentalEntitlementConflictError("Timestamp harus timezone-aware.")
    return value.astimezone(timezone.utc)


def _valid_duration(value: object) -> bool:
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and 1 <= value <= _MAX_DURATION_DAYS
    )


def _audit(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: str,
    details: dict,
) -> None:
    db.add(
        AuditLog(
            admin_user_id=None,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            description=f"Commerce rental entitlement: {action.split('.')[-1]}",
            details=details,
        )
    )


def effective_rental_status(
    entitlement: RentalEntitlement,
    *,
    now: datetime | None = None,
) -> RentalEntitlementStatus:
    current = _aware_utc(now or datetime.now(timezone.utc))
    if (
        entitlement.status is RentalEntitlementStatus.EXPIRED
        or current >= _stored_utc(entitlement.expires_at)
    ):
        return RentalEntitlementStatus.EXPIRED
    return RentalEntitlementStatus.ACTIVE


def grant_paid_rental_entitlements(
    db: Session,
    *,
    order: CommerceOrder,
) -> list[RentalEntitlement]:
    """Materialize RENTAL purchases and time-bounded rights from canonical PAID.

    The caller owns the transaction. Locking the order plus unique constraints
    on the order-item purchase and purchase entitlement make retries safe.
    """
    locked_order = db.scalar(
        select(CommerceOrder)
        .where(CommerceOrder.id == order.id)
        .execution_options(populate_existing=True)
        .with_for_update()
    )
    if locked_order is None or locked_order.status is not CommerceOrderStatus.PAID:
        raise RentalEntitlementConflictError("Order belum canonical PAID.")

    paid_payments = list(
        db.scalars(
            select(CommercePayment)
            .where(
                CommercePayment.order_id == locked_order.id,
                CommercePayment.status == CommercePaymentStatus.PAID,
            )
            .order_by(CommercePayment.id)
            .with_for_update()
        ).all()
    )
    if len(paid_payments) != 1:
        raise RentalEntitlementConflictError(
            "Order harus memiliki tepat satu payment canonical PAID."
        )
    payment = paid_payments[0]
    if (
        payment.paid_at is None
        or payment.amount != locked_order.total_amount
        or payment.currency != locked_order.currency
    ):
        raise RentalEntitlementConflictError("Payment PAID tidak cocok dengan order.")
    paid_at = _stored_utc(payment.paid_at)

    items = list(
        db.scalars(
            select(CommerceOrderItem)
            .where(CommerceOrderItem.order_id == locked_order.id)
            .order_by(CommerceOrderItem.id)
        ).all()
    )
    granted: list[RentalEntitlement] = []

    for item in items:
        if _enum_value(item.offer_type).lower() != ProductOfferType.RENTAL.value:
            continue
        if not _valid_duration(item.duration_days):
            # Historical RENTAL rows without a snapshot cannot be reconstructed
            # safely from a mutable catalog. They deliberately fail closed.
            raise RentalEntitlementConflictError(
                "Order item RENTAL tidak memiliki snapshot duration_days valid."
            )

        purchase = db.scalar(
            select(CommercePurchase).where(
                CommercePurchase.order_item_id == item.id
            )
        )
        if purchase is None:
            purchase = CommercePurchase(
                purchase_reference=_stable_reference(
                    "PUR", f"{locked_order.order_reference}:{item.id}"
                ),
                customer_id=locked_order.customer_id,
                order_id=locked_order.id,
                order_item_id=item.id,
                payment_id=payment.id,
                product_id=item.product_id,
                plan_id=item.plan_id,
                offer_id=item.offer_id,
                status=CommercePurchaseStatus.PAID,
                purchased_at=paid_at,
            )
            db.add(purchase)
            db.flush()
            _audit(
                db,
                action="commerce.purchase.create",
                resource_type="commerce_purchase",
                resource_id=purchase.purchase_reference,
                details={
                    "customer_id": purchase.customer_id,
                    "order_reference": locked_order.order_reference,
                    "purchase_reference": purchase.purchase_reference,
                    "product_id": purchase.product_id,
                    "plan_id": purchase.plan_id,
                    "offer_id": purchase.offer_id,
                },
            )
        elif (
            purchase.customer_id != locked_order.customer_id
            or purchase.order_id != locked_order.id
            or purchase.payment_id != payment.id
            or purchase.product_id != item.product_id
            or purchase.plan_id != item.plan_id
            or purchase.offer_id != item.offer_id
            or purchase.status is not CommercePurchaseStatus.PAID
            or _stored_utc(purchase.purchased_at) != paid_at
        ):
            raise RentalEntitlementConflictError("Purchase existing tidak konsisten.")

        entitlement = db.scalar(
            select(RentalEntitlement).where(
                RentalEntitlement.purchase_id == purchase.id
            )
        )
        try:
            expires_at = paid_at + timedelta(days=item.duration_days)
        except OverflowError as exc:
            raise RentalEntitlementConflictError(
                "Snapshot duration_days tidak menghasilkan expiry valid."
            ) from exc
        if entitlement is not None:
            if (
                entitlement.customer_id != purchase.customer_id
                or entitlement.order_id != purchase.order_id
                or entitlement.product_id != purchase.product_id
                or entitlement.plan_id != purchase.plan_id
                or entitlement.offer_id != purchase.offer_id
                or entitlement.duration_days != item.duration_days
                or _stored_utc(entitlement.starts_at) != paid_at
                or _stored_utc(entitlement.expires_at) != expires_at
            ):
                raise RentalEntitlementConflictError(
                    "Rental entitlement existing tidak konsisten."
                )
            granted.append(entitlement)
            continue

        entitlement = RentalEntitlement(
            entitlement_reference=_stable_reference(
                "RNT", f"{purchase.purchase_reference}:RENTAL"
            ),
            purchase_id=purchase.id,
            customer_id=purchase.customer_id,
            order_id=purchase.order_id,
            product_id=purchase.product_id,
            plan_id=purchase.plan_id,
            offer_id=purchase.offer_id,
            duration_days=item.duration_days,
            starts_at=paid_at,
            expires_at=expires_at,
            status=RentalEntitlementStatus.ACTIVE,
        )
        db.add(entitlement)
        db.flush()
        _audit(
            db,
            action="commerce.rental_entitlement.grant",
            resource_type="rental_entitlement",
            resource_id=entitlement.entitlement_reference,
            details={
                "customer_id": entitlement.customer_id,
                "order_reference": locked_order.order_reference,
                "purchase_reference": purchase.purchase_reference,
                "entitlement_reference": entitlement.entitlement_reference,
                "duration_days": entitlement.duration_days,
                "starts_at": entitlement.starts_at.isoformat(),
                "expires_at": entitlement.expires_at.isoformat(),
            },
        )
        granted.append(entitlement)

    db.flush()
    return granted


def get_canonical_customer_rental_chain(
    db: Session,
    *,
    customer_id: int,
    entitlement_reference: str | None = None,
    entitlement_id: int | None = None,
) -> tuple[
    RentalEntitlement,
    CommercePurchase,
    CommerceOrder,
    CommerceOrderItem,
] | None:
    if entitlement_reference is not None and not _PUBLIC_REFERENCE_RE.fullmatch(
        entitlement_reference or ""
    ):
        return None
    if entitlement_reference is None and entitlement_id is None:
        return None

    statement = (
        select(
            RentalEntitlement,
            CommercePurchase,
            CommerceOrder,
            CommerceOrderItem,
        )
        .join(
            CommercePurchase,
            and_(
                CommercePurchase.id == RentalEntitlement.purchase_id,
                CommercePurchase.customer_id == RentalEntitlement.customer_id,
                CommercePurchase.order_id == RentalEntitlement.order_id,
                CommercePurchase.product_id == RentalEntitlement.product_id,
                CommercePurchase.plan_id == RentalEntitlement.plan_id,
                CommercePurchase.offer_id == RentalEntitlement.offer_id,
            ),
        )
        .join(
            CommerceOrder,
            and_(
                CommerceOrder.id == CommercePurchase.order_id,
                CommerceOrder.customer_id == CommercePurchase.customer_id,
            ),
        )
        .join(
            CommerceOrderItem,
            and_(
                CommerceOrderItem.id == CommercePurchase.order_item_id,
                CommerceOrderItem.order_id == CommercePurchase.order_id,
                CommerceOrderItem.product_id == CommercePurchase.product_id,
                CommerceOrderItem.plan_id == CommercePurchase.plan_id,
                CommerceOrderItem.offer_id == CommercePurchase.offer_id,
                CommerceOrderItem.duration_days == RentalEntitlement.duration_days,
            ),
        )
        .where(
            RentalEntitlement.customer_id == customer_id,
            CommercePurchase.customer_id == customer_id,
            CommercePurchase.status == CommercePurchaseStatus.PAID,
            CommerceOrder.status == CommerceOrderStatus.PAID,
            CommerceOrderItem.offer_type == ProductOfferType.RENTAL.value,
        )
    )
    if entitlement_reference is not None:
        statement = statement.where(
            RentalEntitlement.entitlement_reference == entitlement_reference
        )
    else:
        statement = statement.where(RentalEntitlement.id == entitlement_id)

    row = db.execute(statement).one_or_none()
    if row is None:
        return None
    entitlement, purchase, order, item = row
    expected_start = _stored_utc(purchase.purchased_at)
    try:
        expected_expiry = expected_start + timedelta(days=item.duration_days)
    except (OverflowError, TypeError):
        return None
    if (
        not _valid_duration(item.duration_days)
        or _stored_utc(entitlement.starts_at) != expected_start
        or _stored_utc(entitlement.expires_at) != expected_expiry
    ):
        return None
    return entitlement, purchase, order, item


def list_customer_rental_entitlements(
    db: Session,
    *,
    customer_id: int,
) -> list[RentalEntitlement]:
    candidates = list(
        db.scalars(
            select(RentalEntitlement)
            .where(RentalEntitlement.customer_id == customer_id)
            .order_by(RentalEntitlement.id.desc())
        ).all()
    )
    return [
        entitlement
        for entitlement in candidates
        if get_canonical_customer_rental_chain(
            db,
            customer_id=customer_id,
            entitlement_id=entitlement.id,
        )
        is not None
    ]


def get_customer_rental_entitlement(
    db: Session,
    *,
    customer_id: int,
    entitlement_reference: str,
) -> RentalEntitlement | None:
    chain = get_canonical_customer_rental_chain(
        db,
        customer_id=customer_id,
        entitlement_reference=entitlement_reference,
    )
    return chain[0] if chain is not None else None


def expire_due_rental_entitlements(
    db: Session,
    *,
    now: datetime | None = None,
    commit: bool = True,
) -> int:
    """Optionally persist elapsed ACTIVE rows; reads never depend on this job."""
    current = _aware_utc(now or datetime.now(timezone.utc))
    due = list(
        db.scalars(
            select(RentalEntitlement)
            .where(
                RentalEntitlement.status == RentalEntitlementStatus.ACTIVE,
                RentalEntitlement.expires_at <= current,
            )
            .order_by(RentalEntitlement.id)
            .with_for_update()
        ).all()
    )
    for entitlement in due:
        entitlement.status = RentalEntitlementStatus.EXPIRED
    if commit:
        db.commit()
    else:
        db.flush()
    return len(due)
