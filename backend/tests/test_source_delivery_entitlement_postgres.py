"""PostgreSQL row-lock/unique proof for COM-011 source entitlements."""

import os
import threading
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import pytest

if os.getenv("SOURCE_DELIVERY_POSTGRES_TEST") != "1":
    pytest.skip(
        "Source delivery PostgreSQL test requires explicit opt-in.",
        allow_module_level=True,
    )
if os.getenv("APP_ENV") != "test":
    raise RuntimeError("APP_ENV harus persis 'test'.")

from sqlalchemy import create_engine, func, select  # noqa: E402
from sqlalchemy.exc import IntegrityError  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.models import (  # noqa: E402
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
    SourceArtifactRelease,
    SourceDeliveryEntitlement,
    SourceDeliveryEntitlementRelease,
)
from app.services.source_delivery_service import (  # noqa: E402
    create_source_artifact_release,
    grant_paid_source_entitlements,
)


DATABASE_URL = os.getenv("DATABASE_URL", "")
parts = urlsplit(DATABASE_URL.replace("postgresql+psycopg", "http", 1))
database_name = parts.path.lstrip("/").lower()
if not DATABASE_URL.startswith("postgresql+psycopg"):
    raise RuntimeError("DATABASE_URL harus memakai postgresql+psycopg.")
if parts.hostname not in {"127.0.0.1", "localhost", "::1"}:
    raise RuntimeError("PostgreSQL entitlement test hanya boleh loopback.")
if not database_name.endswith("_test"):
    raise RuntimeError("Database entitlement harus bernama *_test.")
if any(fragment in database_name for fragment in ("prod", "live", "staging")):
    raise RuntimeError("Database entitlement terlihat non-disposable.")


def seed_paid_graph(
    db: Session,
    *,
    suffix: str,
    customer: Customer | None = None,
) -> tuple[
    Customer,
    CommerceOrder,
    CommerceOrderItem,
    CommercePayment,
    Product,
    ProductPlan,
    ProductOffer,
]:
    paid_at = datetime.now(timezone.utc)
    if customer is None:
        customer = Customer(
            telegram_user_id=8_000_000_000 + sum(ord(char) for char in suffix),
            is_active=True,
        )
        db.add(customer)
        db.flush()
    product = Product(slug=f"com011-integrity-{suffix}", name=f"Product {suffix}")
    db.add(product)
    db.flush()
    plan = ProductPlan(
        product_id=product.id,
        code=f"PLAN-{suffix}",
        slug=f"plan-{suffix}",
        name=f"Plan {suffix}",
        is_active=True,
    )
    db.add(plan)
    db.flush()
    offer = ProductOffer(
        plan_id=plan.id,
        slug=f"offer-{suffix}",
        name=f"Source {suffix}",
        offer_type=ProductOfferType.SOURCE,
        price=300_000,
        is_active=True,
    )
    db.add(offer)
    db.flush()
    order = CommerceOrder(
        order_reference=f"ORD-INTEGRITY-{suffix}",
        customer_id=customer.id,
        status=CommerceOrderStatus.PAID,
        currency="IDR",
        subtotal_amount=300_000,
        total_amount=300_000,
        request_id=f"integrity-order-{suffix}",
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
        offer_type=ProductOfferType.SOURCE.value,
        quantity=1,
        unit_amount=300_000,
        line_total=300_000,
    )
    payment = CommercePayment(
        payment_reference=f"PAY-INTEGRITY-{suffix}",
        order_id=order.id,
        request_id=f"integrity-payment-{suffix}",
        provider_code="DOKU_CHECKOUT_SANDBOX",
        provider_payment_id=f"PAY-INTEGRITY-{suffix}",
        amount=300_000,
        currency="IDR",
        status=CommercePaymentStatus.PAID,
        paid_at=paid_at,
    )
    db.add_all([item, payment])
    db.flush()
    return customer, order, item, payment, product, plan, offer


def purchase_row(
    *,
    reference: str,
    customer_id: int,
    order_id: int,
    item: CommerceOrderItem,
    payment_id: int,
    product_id: int | None = None,
    plan_id: int | None = None,
    offer_id: int | None = None,
) -> CommercePurchase:
    return CommercePurchase(
        purchase_reference=reference,
        customer_id=customer_id,
        order_id=order_id,
        order_item_id=item.id,
        payment_id=payment_id,
        product_id=product_id if product_id is not None else item.product_id,
        plan_id=plan_id if plan_id is not None else item.plan_id,
        offer_id=offer_id if offer_id is not None else item.offer_id,
        purchased_at=datetime.now(timezone.utc),
    )


def rejects_integrity_error(db: Session, row) -> None:
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(row)
            db.flush()


def test_postgres_rejects_all_relational_mismatch_attacks() -> None:
    engine = create_engine(DATABASE_URL)
    with Session(engine) as db:
        customer_a, order_a, item_a, payment_a, product_a, plan_a, offer_a = (
            seed_paid_graph(db, suffix="attack-a")
        )
        _, order_b, item_b, payment_b, product_b, plan_b, _ = seed_paid_graph(
            db,
            suffix="attack-b",
            customer=customer_a,
        )
        customer_b = Customer(telegram_user_id=8_999_999_999, is_active=True)
        db.add(customer_b)
        db.flush()

        rejects_integrity_error(
            db,
            purchase_row(
                reference="PUR-PG-WRONG-ITEM",
                customer_id=customer_a.id,
                order_id=order_b.id,
                item=item_a,
                payment_id=payment_b.id,
            ),
        )
        rejects_integrity_error(
            db,
            purchase_row(
                reference="PUR-PG-WRONG-CUSTOMER",
                customer_id=customer_b.id,
                order_id=order_a.id,
                item=item_a,
                payment_id=payment_a.id,
            ),
        )
        rejects_integrity_error(
            db,
            purchase_row(
                reference="PUR-PG-WRONG-PAYMENT",
                customer_id=customer_a.id,
                order_id=order_a.id,
                item=item_a,
                payment_id=payment_b.id,
            ),
        )

        purchase = purchase_row(
            reference="PUR-PG-CANONICAL",
            customer_id=customer_a.id,
            order_id=order_a.id,
            item=item_a,
            payment_id=payment_a.id,
        )
        db.add(purchase)
        db.flush()
        rejects_integrity_error(
            db,
            SourceDeliveryEntitlement(
                entitlement_reference="ENT-33333333333333333333",
                purchase_id=purchase.id,
                customer_id=customer_b.id,
                order_id=purchase.order_id,
                product_id=purchase.product_id,
                plan_id=purchase.plan_id,
                offer_id=purchase.offer_id,
                granted_at=datetime.now(timezone.utc),
            ),
        )
        rejects_integrity_error(
            db,
            SourceDeliveryEntitlement(
                entitlement_reference="ENT-44444444444444444444",
                purchase_id=purchase.id,
                customer_id=purchase.customer_id,
                order_id=purchase.order_id,
                product_id=product_b.id,
                plan_id=plan_b.id,
                offer_id=item_b.offer_id,
                granted_at=datetime.now(timezone.utc),
            ),
        )

        entitlement = SourceDeliveryEntitlement(
            entitlement_reference="ENT-55555555555555555555",
            purchase_id=purchase.id,
            customer_id=purchase.customer_id,
            order_id=purchase.order_id,
            product_id=purchase.product_id,
            plan_id=purchase.plan_id,
            offer_id=purchase.offer_id,
            granted_at=datetime.now(timezone.utc),
        )
        db.add(entitlement)
        db.flush()
        release_b = SourceArtifactRelease(
            release_reference="REL-66666666666666666666",
            product_id=product_b.id,
            plan_id=plan_b.id,
            version="attack-1",
            artifact_reference="attack-product-b-v1",
            released_at=datetime.now(timezone.utc),
        )
        db.add(release_b)
        db.flush()
        rejects_integrity_error(
            db,
            SourceDeliveryEntitlementRelease(
                entitlement_id=entitlement.id,
                release_id=release_b.id,
                product_id=product_a.id,
                plan_id=plan_a.id,
                granted_at=datetime.now(timezone.utc),
            ),
        )
        db.rollback()
    engine.dispose()


def test_concurrent_paid_grant_creates_one_purchase_and_entitlement() -> None:
    engine = create_engine(DATABASE_URL, pool_size=4, max_overflow=2)
    paid_at = datetime.now(timezone.utc)
    with Session(engine) as db:
        customer = Customer(telegram_user_id=9_811_223_344, is_active=True)
        product = Product(slug="com011-pg-source", name="COM-011 Source")
        db.add_all([customer, product])
        db.flush()
        plan = ProductPlan(
            product_id=product.id,
            code="SOURCE",
            slug="source",
            name="Source",
            is_active=True,
        )
        db.add(plan)
        db.flush()
        offer = ProductOffer(
            plan_id=plan.id,
            slug="com011-pg-source-offer",
            name="Source Code",
            offer_type=ProductOfferType.SOURCE,
            price=300_000,
            is_active=True,
        )
        db.add(offer)
        db.flush()
        order = CommerceOrder(
            order_reference="ORD-COM011POSTGRES",
            customer_id=customer.id,
            status=CommerceOrderStatus.PAID,
            currency="IDR",
            subtotal_amount=300_000,
            total_amount=300_000,
            request_id="com011-pg-order",
            submitted_at=paid_at,
        )
        db.add(order)
        db.flush()
        db.add(
            CommerceOrderItem(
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
                offer_type=ProductOfferType.SOURCE.value,
                quantity=1,
                unit_amount=300_000,
                line_total=300_000,
            )
        )
        db.add(
            CommercePayment(
                payment_reference="PAY-COM011POSTGRES",
                order_id=order.id,
                request_id="com011-pg-payment",
                provider_code="DOKU_CHECKOUT_SANDBOX",
                provider_payment_id="PAY-COM011POSTGRES",
                amount=300_000,
                currency="IDR",
                status=CommercePaymentStatus.PAID,
                paid_at=paid_at,
            )
        )
        db.commit()
        create_source_artifact_release(
            db,
            product_id=product.id,
            plan_id=plan.id,
            version="1.0.0",
            artifact_reference="com011-pg-source-v1",
            checksum_sha256="d" * 64,
            released_at=paid_at - timedelta(days=1),
        )
        order_id = order.id

    barrier = threading.Barrier(2)
    references: list[str] = []
    errors: list[Exception] = []

    def grant() -> None:
        try:
            with Session(engine) as db:
                order = db.get(CommerceOrder, order_id)
                barrier.wait(timeout=20)
                entitlement = grant_paid_source_entitlements(db, order=order)[0]
                db.commit()
                references.append(entitlement.entitlement_reference)
        except Exception as exc:  # pragma: no cover - asserted below
            errors.append(exc)

    threads = [threading.Thread(target=grant) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert errors == []
    assert len(references) == 2
    assert len(set(references)) == 1
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(CommercePurchase)) == 1
        assert (
            db.scalar(select(func.count()).select_from(SourceDeliveryEntitlement))
            == 1
        )
        assert (
            db.scalar(
                select(func.count()).select_from(SourceDeliveryEntitlementRelease)
            )
            == 1
        )
    engine.dispose()
