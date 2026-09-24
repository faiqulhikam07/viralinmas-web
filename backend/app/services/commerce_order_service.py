from datetime import datetime, timezone
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    CommerceOrder,
    CommerceOrderItem,
    CommerceOrderStatus,
    Customer,
    Product,
    ProductOffer,
    ProductOfferType,
    ProductPlan,
)


class OrderNotFoundError(Exception):
    pass


class OrderConflictError(Exception):
    pass


_MONEY_UPPER_BOUND = 10**15
_MAX_QUANTITY = 10000


def _stable_reference(request_id: str) -> str:
    digest = sha256(request_id.encode("utf-8")).hexdigest().upper()
    return f"ORD-{digest[:20]}"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _audit(
    db: Session,
    *,
    owner: AdminUser | None,
    action: str,
    order: CommerceOrder,
    details: dict,
) -> None:
    db.add(
        AuditLog(
            admin_user_id=owner.id if owner is not None else None,
            action=action,
            resource_type="commerce_order",
            resource_id=order.order_reference,
            description=f"Commerce order {action.split('.')[-1]}: {order.order_reference}",
            details=details,
        )
    )


def _payload_fingerprint(items: list[dict]) -> list[dict]:
    return [
        {
            "product_id": item["product_id"],
            "plan_id": item["plan_id"],
            "offer_id": item["offer_id"],
            "quantity": item["quantity"],
            "unit_amount": item["unit_amount"],
        }
        for item in items
    ]


def _order_matches_payload(
    db: Session,
    order: CommerceOrder,
    *,
    customer_id: int,
    items: list[dict],
) -> bool:
    if order.customer_id != customer_id:
        return False
    existing = sorted(
        (
            {
                "product_id": item.product_id,
                "plan_id": item.plan_id,
                "offer_id": item.offer_id,
                "quantity": item.quantity,
                "unit_amount": item.unit_amount,
            }
            for item in get_order_items(db, order.id)
        ),
        key=lambda row: (row["product_id"], row["plan_id"], row["offer_id"]),
    )
    wanted = sorted(
        _payload_fingerprint(items),
        key=lambda row: (row["product_id"], row["plan_id"], row["offer_id"]),
    )
    return existing == wanted


def list_orders(
    db: Session,
    *,
    customer_id: int | None = None,
    status: CommerceOrderStatus | None = None,
) -> list[CommerceOrder]:
    query = select(CommerceOrder).order_by(CommerceOrder.id.desc())
    if customer_id is not None:
        query = query.where(CommerceOrder.customer_id == customer_id)
    if status is not None:
        query = query.where(CommerceOrder.status == status)
    return list(db.scalars(query).all())


def get_order(db: Session, order_id: int) -> CommerceOrder | None:
    return db.get(CommerceOrder, order_id)


def get_order_by_reference(db: Session, reference: str) -> CommerceOrder | None:
    return db.scalar(
        select(CommerceOrder).where(
            CommerceOrder.order_reference == reference
        )
    )


def list_customer_orders(
    db: Session,
    *,
    customer_id: int,
    status: CommerceOrderStatus | None = None,
) -> list[CommerceOrder]:
    query = (
        select(CommerceOrder)
        .where(CommerceOrder.customer_id == customer_id)
        .order_by(CommerceOrder.id.desc())
    )
    if status is not None:
        query = query.where(CommerceOrder.status == status)
    return list(db.scalars(query).all())


def get_customer_order_by_reference(
    db: Session,
    *,
    customer_id: int,
    order_reference: str,
) -> CommerceOrder | None:
    return db.scalar(
        select(CommerceOrder).where(
            CommerceOrder.customer_id == customer_id,
            CommerceOrder.order_reference == order_reference,
        )
    )


def get_order_items(db: Session, order_id: int) -> list[CommerceOrderItem]:
    return list(
        db.scalars(
            select(CommerceOrderItem)
            .where(CommerceOrderItem.order_id == order_id)
            .order_by(CommerceOrderItem.id)
        ).all()
    )


def create_order(
    *,
    db: Session,
    owner: AdminUser | None,
    customer_id: int,
    request_id: str,
    items: list[dict],
    commit: bool = True,
) -> tuple[CommerceOrder, bool]:
    """Create a DRAFT order atomically. Returns (order, replayed).

    Same request_id + same payload replays the existing order without a
    new audit event. Same request_id + different payload is a conflict.
    """
    request_id = (request_id or "").strip()
    if not request_id:
        raise OrderConflictError("request_id wajib diisi.")
    if len(items) == 0:
        raise OrderConflictError("Order harus memiliki minimal satu item.")

    reference = _stable_reference(request_id)

    try:
        customer = db.scalar(
            select(Customer)
            .where(Customer.id == customer_id)
            .with_for_update()
        )
        if customer is None:
            raise OrderNotFoundError("Customer tidak ditemukan.")
        if not customer.is_active:
            raise OrderConflictError("Customer tidak aktif.")

        existing = db.scalar(
            select(CommerceOrder).where(
                CommerceOrder.request_id == request_id
            )
        )
        if existing is not None:
            if not _order_matches_payload(db,
                existing, customer_id=customer_id, items=items
            ):
                raise OrderConflictError(
                    "request_id sudah digunakan dengan data order yang berbeda."
                )
            return existing, True

        # Validate hierarchy + build snapshots before persisting anything.
        snapshots: list[dict] = []
        subtotal = 0
        for item in items:
            quantity = item.get("quantity")
            unit_amount = item.get("unit_amount")
            if (
                not isinstance(quantity, int)
                or isinstance(quantity, bool)
                or quantity <= 0
                or quantity > _MAX_QUANTITY
            ):
                raise OrderConflictError("quantity harus bilangan bulat 1..10000.")
            if (
                not isinstance(unit_amount, int)
                or isinstance(unit_amount, bool)
                or unit_amount <= 0
                or unit_amount > _MONEY_UPPER_BOUND
            ):
                raise OrderConflictError(
                    "unit_amount harus bilangan bulat IDR positif."
                )

            product = db.get(Product, item.get("product_id"))
            plan = db.get(ProductPlan, item.get("plan_id"))
            offer = db.get(ProductOffer, item.get("offer_id"))
            if product is None or not product.is_active:
                raise OrderNotFoundError("Product tidak ditemukan atau nonaktif.")
            if plan is None or not plan.is_active:
                raise OrderNotFoundError("Plan tidak ditemukan atau nonaktif.")
            if offer is None or not offer.is_active:
                raise OrderNotFoundError("Offer tidak ditemukan atau nonaktif.")
            if plan.product_id != product.id:
                raise OrderConflictError(
                    "Plan tidak termasuk dalam Product yang dipilih."
                )
            if offer.plan_id != plan.id:
                raise OrderConflictError(
                    "Offer tidak termasuk dalam Plan yang dipilih."
                )

            offer_type = (
                offer.offer_type.value
                if hasattr(offer.offer_type, "value")
                else str(offer.offer_type)
            ).lower()
            if offer_type == ProductOfferType.RENTAL.value:
                if (
                    not isinstance(offer.duration_days, int)
                    or isinstance(offer.duration_days, bool)
                    or not 1 <= offer.duration_days <= 3650
                ):
                    raise OrderConflictError(
                        "Offer RENTAL tidak memiliki duration_days yang valid."
                    )
                duration_days = offer.duration_days
            elif offer_type == ProductOfferType.SOURCE.value:
                if offer.duration_days is not None:
                    raise OrderConflictError(
                        "Offer SOURCE tidak boleh memiliki duration_days."
                    )
                duration_days = None
            else:
                raise OrderConflictError("Tipe offer tidak didukung.")

            line_total = quantity * unit_amount
            if line_total > _MONEY_UPPER_BOUND:
                raise OrderConflictError("line_total melebihi batas wajar.")
            subtotal += line_total
            if subtotal > _MONEY_UPPER_BOUND:
                raise OrderConflictError("total order melebihi batas wajar.")

            snapshots.append(
                {
                    "product_id": product.id,
                    "plan_id": plan.id,
                    "offer_id": offer.id,
                    "product_slug": product.slug,
                    "plan_slug": plan.slug,
                    "offer_slug": offer.slug,
                    "product_name": product.name,
                    "plan_name": plan.name,
                    "offer_name": offer.name,
                    "offer_type": offer_type,
                    "duration_days": duration_days,
                    "quantity": quantity,
                    "unit_amount": unit_amount,
                    "line_total": line_total,
                }
            )

        order = CommerceOrder(
            order_reference=reference,
            customer_id=customer.id,
            status=CommerceOrderStatus.DRAFT,
            currency="IDR",
            subtotal_amount=subtotal,
            total_amount=subtotal,
            request_id=request_id,
        )
        db.add(order)
        db.flush()

        for snapshot in snapshots:
            db.add(CommerceOrderItem(order_id=order.id, **snapshot))
        db.flush()

        _audit(
            db,
            owner=owner,
            action="commerce.order.create",
            order=order,
            details={
                "request_id": request_id,
                "order_reference": reference,
                "customer_id": customer.id,
                "item_count": len(snapshots),
                "total_amount": subtotal,
            },
        )

        if commit:
            db.commit()
            db.refresh(order)
        else:
            db.flush()
        return order, False
    except (OrderNotFoundError, OrderConflictError):
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        existing = db.scalar(
            select(CommerceOrder).where(
                CommerceOrder.request_id == request_id
            )
        )
        if existing is None:
            raise OrderConflictError(
                "Order gagal dibuat karena konflik data."
            ) from exc
        if not _order_matches_payload(db,
            existing, customer_id=customer_id, items=items
        ):
            raise OrderConflictError(
                "request_id sudah digunakan dengan data order yang berbeda."
            ) from exc
        return existing, True


def submit_order(
    *, db: Session, owner: AdminUser | None, order: CommerceOrder, commit: bool = True
) -> tuple[CommerceOrder, bool]:
    """DRAFT → AWAITING_PAYMENT. Idempotent no-op when already submitted."""
    if order.status == CommerceOrderStatus.AWAITING_PAYMENT:
        return order, False
    if order.status != CommerceOrderStatus.DRAFT:
        raise OrderConflictError(
            f"Order {order.order_reference} tidak dapat disubmit dari status {order.status.value}."
        )

    order.status = CommerceOrderStatus.AWAITING_PAYMENT
    order.submitted_at = _now()
    _audit(
        db,
        owner=owner,
        action="commerce.order.submit",
        order=order,
        details={
            "order_reference": order.order_reference,
            "total_amount": order.total_amount,
        },
    )
    if commit:
        db.commit()
        db.refresh(order)
    else:
        db.flush()
    return order, True


def cancel_order(
    *, db: Session, owner: AdminUser, order: CommerceOrder
) -> tuple[CommerceOrder, bool]:
    """DRAFT/AWAITING_PAYMENT → CANCELLED. Idempotent no-op when cancelled."""
    if order.status == CommerceOrderStatus.CANCELLED:
        return order, False
    if order.status not in (
        CommerceOrderStatus.DRAFT,
        CommerceOrderStatus.AWAITING_PAYMENT,
    ):
        raise OrderConflictError(
            f"Order {order.order_reference} tidak dapat dibatalkan dari status {order.status.value}."
        )

    order.status = CommerceOrderStatus.CANCELLED
    order.cancelled_at = _now()
    _audit(
        db,
        owner=owner,
        action="commerce.order.cancel",
        order=order,
        details={"order_reference": order.order_reference},
    )
    db.commit()
    db.refresh(order)
    return order, True
