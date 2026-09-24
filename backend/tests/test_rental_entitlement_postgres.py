"""Opt-in PostgreSQL locking/constraint proof for COM-012 rental rights."""

import os
import threading
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import pytest

if os.getenv("RENTAL_ENTITLEMENT_POSTGRES_TEST") != "1":
    pytest.skip(
        "Rental entitlement PostgreSQL test requires explicit opt-in.",
        allow_module_level=True,
    )
if os.getenv("APP_ENV") != "test":
    raise RuntimeError("APP_ENV harus persis 'test'.")

from sqlalchemy import create_engine, func, select  # noqa: E402
from sqlalchemy.exc import IntegrityError  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.models import (  # noqa: E402
    AuditLog,
    CommerceOrder,
    CommerceOrderItem,
    CommerceOrderStatus,
    CommercePayment,
    CommercePaymentStatus,
    CommercePurchase,
    Customer,
    Product,
    ProductOffer,
    ProductOfferType,
    ProductPlan,
    RentalEntitlement,
)
from app.services.rental_entitlement_service import (  # noqa: E402
    grant_paid_rental_entitlements,
)


DATABASE_URL = os.getenv("DATABASE_URL", "")
parts = urlsplit(DATABASE_URL.replace("postgresql+psycopg", "http", 1))
database_name = parts.path.lstrip("/").lower()
if not DATABASE_URL.startswith("postgresql+psycopg"):
    raise RuntimeError("DATABASE_URL harus memakai postgresql+psycopg.")
if parts.hostname not in {"127.0.0.1", "localhost", "::1"}:
    raise RuntimeError("PostgreSQL rental test hanya boleh loopback.")
if not database_name.endswith("_test"):
    raise RuntimeError("Database rental harus bernama *_test.")
if any(fragment in database_name for fragment in ("prod", "live", "staging")):
    raise RuntimeError("Database rental terlihat non-disposable.")

PREFIX = f"com012-{os.getpid()}-"
_sequence = [0]


def seed_paid_rental(
    db: Session,
) -> tuple[CommerceOrder, CommerceOrderItem, CommercePayment, Customer]:
    _sequence[0] += 1
    suffix = f"{PREFIX}{_sequence[0]}"
    paid_at = datetime.now(timezone.utc)
    customer = Customer(
        telegram_user_id=8_200_000_000 + os.getpid() * 100 + _sequence[0],
        is_active=True,
    )
    db.add(customer)
    db.flush()
    product = Product(slug=f"product-{suffix}", name="Rental Product")
    db.add(product)
    db.flush()
    plan = ProductPlan(
        product_id=product.id,
        code=f"PLAN-{_sequence[0]}",
        slug=f"plan-{suffix}",
        name="Rental Plan",
        is_active=True,
    )
    db.add(plan)
    db.flush()
    offer = ProductOffer(
        plan_id=plan.id,
        slug=f"offer-{suffix}",
        name="Rental 30",
        offer_type=ProductOfferType.RENTAL,
        duration_days=30,
        price=200_000,
        is_active=True,
    )
    db.add(offer)
    db.flush()
    order = CommerceOrder(
        order_reference=f"ORD-{suffix}",
        customer_id=customer.id,
        status=CommerceOrderStatus.PAID,
        currency="IDR",
        subtotal_amount=200_000,
        total_amount=200_000,
        request_id=f"{suffix}-order",
        submitted_at=paid_at,
    )
    db.add(order)
    db.flush()
    item = CommerceOrderItem(
        order_id=order.id,
        product_id=product.id,
        plan_id=plan.id,
        offer_id=offer.id,
        product_slug=product.slug,
        plan_slug=plan.slug,
        offer_slug=offer.slug,
        product_name=product.name,
        plan_name=plan.name,
        offer_name=offer.name,
        offer_type=ProductOfferType.RENTAL.value,
        duration_days=30,
        quantity=1,
        unit_amount=200_000,
        line_total=200_000,
    )
    payment = CommercePayment(
        payment_reference=f"PAY-{suffix}",
        order_id=order.id,
        request_id=f"{suffix}-payment",
        provider_code="DOKU_CHECKOUT_SANDBOX",
        provider_payment_id=f"PAY-{suffix}",
        amount=200_000,
        currency="IDR",
        status=CommercePaymentStatus.PAID,
        paid_at=paid_at,
    )
    db.add_all([item, payment])
    db.commit()
    return order, item, payment, customer


def cleanup(engine) -> None:
    with Session(engine) as db:
        orders = list(
            db.scalars(
                select(CommerceOrder).where(
                    CommerceOrder.request_id.like(f"{PREFIX}%")
                )
            ).all()
        )
        order_ids = [order.id for order in orders]
        purchases = (
            list(
                db.scalars(
                    select(CommercePurchase).where(
                        CommercePurchase.order_id.in_(order_ids)
                    )
                ).all()
            )
            if order_ids
            else []
        )
        purchase_ids = [purchase.id for purchase in purchases]
        entitlements = (
            list(
                db.scalars(
                    select(RentalEntitlement).where(
                        RentalEntitlement.purchase_id.in_(purchase_ids)
                    )
                ).all()
            )
            if purchase_ids
            else []
        )
        resource_ids = [purchase.purchase_reference for purchase in purchases] + [
            entitlement.entitlement_reference for entitlement in entitlements
        ]
        for entitlement in entitlements:
            db.delete(entitlement)
        db.flush()
        for purchase in purchases:
            db.delete(purchase)
        db.flush()
        if resource_ids:
            for audit in db.scalars(
                select(AuditLog).where(AuditLog.resource_id.in_(resource_ids))
            ).all():
                db.delete(audit)
        if order_ids:
            for payment in db.scalars(
                select(CommercePayment).where(
                    CommercePayment.order_id.in_(order_ids)
                )
            ).all():
                db.delete(payment)
        db.flush()
        for order in orders:
            db.delete(order)
        db.commit()


def test_postgres_concurrent_retry_creates_exactly_one_purchase_and_rental() -> None:
    engine = create_engine(DATABASE_URL)
    try:
        with Session(engine) as db:
            order, _, _, _ = seed_paid_rental(db)
            order_id = order.id

        barrier = threading.Barrier(2)
        results: list[str] = []

        def grant() -> None:
            try:
                with Session(engine) as db:
                    order = db.get(CommerceOrder, order_id)
                    barrier.wait(timeout=30)
                    rows = grant_paid_rental_entitlements(db, order=order)
                    db.commit()
                    results.append(rows[0].entitlement_reference)
            except Exception as exc:  # pragma: no cover - surfaced in assertion
                results.append(f"error:{type(exc).__name__}")

        threads = [threading.Thread(target=grant) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        assert len(results) == 2
        assert all(not result.startswith("error:") for result in results), results
        assert len(set(results)) == 1
        with Session(engine) as db:
            assert (
                db.scalar(
                    select(func.count())
                    .select_from(CommercePurchase)
                    .where(CommercePurchase.order_id == order_id)
                )
                == 1
            )
            assert (
                db.scalar(
                    select(func.count())
                    .select_from(RentalEntitlement)
                    .where(RentalEntitlement.order_id == order_id)
                )
                == 1
            )
    finally:
        cleanup(engine)
        engine.dispose()


def test_postgres_rejects_cross_customer_rental_identity() -> None:
    engine = create_engine(DATABASE_URL)
    try:
        with Session(engine) as db:
            order, item, payment, customer = seed_paid_rental(db)
            purchase = CommercePurchase(
                purchase_reference=f"PUR-{PREFIX}-constraint",
                customer_id=customer.id,
                order_id=order.id,
                order_item_id=item.id,
                payment_id=payment.id,
                product_id=item.product_id,
                plan_id=item.plan_id,
                offer_id=item.offer_id,
                purchased_at=payment.paid_at,
            )
            db.add(purchase)
            db.flush()
            foreign = Customer(
                telegram_user_id=8_300_000_000 + os.getpid(),
                is_active=True,
            )
            db.add(foreign)
            db.flush()
            db.add(
                RentalEntitlement(
                    entitlement_reference="RNT-99999999999999999999",
                    purchase_id=purchase.id,
                    customer_id=foreign.id,
                    order_id=purchase.order_id,
                    product_id=purchase.product_id,
                    plan_id=purchase.plan_id,
                    offer_id=purchase.offer_id,
                    duration_days=30,
                    starts_at=purchase.purchased_at,
                    expires_at=purchase.purchased_at + timedelta(days=30),
                )
            )
            with pytest.raises(IntegrityError):
                db.flush()
            db.rollback()
    finally:
        cleanup(engine)
        engine.dispose()
