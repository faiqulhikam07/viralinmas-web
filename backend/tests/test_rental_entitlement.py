import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import JSON, MetaData, create_engine, event, func, select
from sqlalchemy.dialects.postgresql import ENUM, JSONB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.session import get_db
from app.main import app
from app.models import (
    AdminUser,
    AuditLog,
    CommerceOrder,
    CommerceOrderItem,
    CommerceOrderStatus,
    CommercePayment,
    CommercePaymentStatus,
    CommercePaymentWebhookEvent,
    CommercePurchase,
    Customer,
    CustomerSession,
    Product,
    ProductOffer,
    ProductOfferType,
    ProductPlan,
    RentalEntitlement,
    RentalEntitlementStatus,
)
from app.services.commerce_payment_webhook_service import (
    NEUTRAL_PAID,
    ProviderWebhookEvent,
    ProviderWebhookReason,
    process_provider_webhook,
)
from app.services.customer_session_service import create_customer_session
from app.services.rental_entitlement_service import (
    RentalEntitlementConflictError,
    effective_rental_status,
    expire_due_rental_entitlements,
    grant_paid_rental_entitlements,
)


MODELS = (
    AdminUser,
    Customer,
    CustomerSession,
    AuditLog,
    Product,
    ProductPlan,
    ProductOffer,
    CommerceOrder,
    CommerceOrderItem,
    CommercePayment,
    CommercePaymentWebhookEvent,
    CommercePurchase,
    RentalEntitlement,
)

_sequence = [0]


def make_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    metadata = MetaData()
    for model in MODELS:
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
            if isinstance(column.type, ENUM):
                column.type = column.type.as_generic()
    metadata.create_all(engine)
    return Session(engine)


def seed_customer(db: Session, name: str) -> Customer:
    _sequence[0] += 1
    customer = Customer(
        telegram_user_id=9_800_000_000 + _sequence[0],
        telegram_username=name,
        is_active=True,
    )
    db.add(customer)
    db.flush()
    return customer


def seed_order(
    db: Session,
    *,
    customer: Customer,
    offer_type: ProductOfferType = ProductOfferType.RENTAL,
    payment_status: CommercePaymentStatus = CommercePaymentStatus.PENDING,
    duration_days: int | None = 30,
    paid_at: datetime | None = None,
) -> tuple[
    CommerceOrder,
    CommercePayment,
    CommerceOrderItem,
    ProductOffer,
]:
    _sequence[0] += 1
    suffix = _sequence[0]
    product = Product(slug=f"rental-product-{suffix}", name="Rental Product")
    db.add(product)
    db.flush()
    plan = ProductPlan(
        product_id=product.id,
        code=f"RENT-{suffix}",
        slug=f"rent-{suffix}",
        name="Rental Plan",
        is_active=True,
    )
    db.add(plan)
    db.flush()
    snapshot_duration = (
        duration_days if offer_type is ProductOfferType.RENTAL else None
    )
    offer = ProductOffer(
        plan_id=plan.id,
        slug=f"rental-offer-{suffix}",
        name="Rental" if offer_type is ProductOfferType.RENTAL else "Source",
        offer_type=offer_type,
        duration_days=snapshot_duration,
        price=175_000,
        is_active=True,
    )
    db.add(offer)
    db.flush()
    order = CommerceOrder(
        order_reference=f"ORD-RENTAL-{suffix:012d}",
        customer_id=customer.id,
        status=(
            CommerceOrderStatus.PAID
            if payment_status is CommercePaymentStatus.PAID
            else CommerceOrderStatus.AWAITING_PAYMENT
        ),
        currency="IDR",
        subtotal_amount=175_000,
        total_amount=175_000,
        request_id=f"rental-order-{suffix}",
        submitted_at=datetime.now(timezone.utc),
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
        offer_type=offer_type.value,
        duration_days=snapshot_duration,
        quantity=1,
        unit_amount=175_000,
        line_total=175_000,
    )
    payment = CommercePayment(
        payment_reference=f"PAY-RENTAL-{suffix:012d}",
        order_id=order.id,
        request_id=f"rental-payment-{suffix}",
        provider_code="DOKU_CHECKOUT_SANDBOX",
        provider_payment_id=f"PAY-RENTAL-{suffix:012d}",
        amount=175_000,
        currency="IDR",
        status=payment_status,
        paid_at=(
            paid_at or datetime.now(timezone.utc)
            if payment_status is CommercePaymentStatus.PAID
            else None
        ),
    )
    db.add_all([item, payment])
    db.commit()
    return order, payment, item, offer


def paid_event(payment: CommercePayment, event_id: str = "rental-paid-1"):
    return ProviderWebhookEvent(
        provider_code=payment.provider_code,
        provider_event_id=event_id,
        provider_reference=payment.payment_reference,
        status=NEUTRAL_PAID,
        raw_status="SUCCESS",
        amount=payment.amount,
        currency=payment.currency,
        payload_digest="d" * 64,
    )


def make_client(db: Session) -> TestClient:
    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def clear_overrides():
    yield
    app.dependency_overrides.clear()


def test_unpaid_order_cannot_receive_rental_entitlement() -> None:
    with make_session() as db:
        customer = seed_customer(db, "unpaid-rental")
        order, _, _, _ = seed_order(db, customer=customer)

        with pytest.raises(RentalEntitlementConflictError, match="canonical PAID"):
            grant_paid_rental_entitlements(db, order=order)

        assert db.scalar(select(func.count()).select_from(CommercePurchase)) == 0
        assert db.scalar(select(func.count()).select_from(RentalEntitlement)) == 0


def test_paid_rental_webhook_grants_exactly_once_with_exact_expiry() -> None:
    with make_session() as db:
        customer = seed_customer(db, "paid-rental")
        order, payment, _, _ = seed_order(db, customer=customer)
        paid_at = datetime(2026, 9, 25, 7, 30, tzinfo=timezone.utc)

        first = process_provider_webhook(
            db,
            event=paid_event(payment),
            now_factory=lambda: paid_at,
        )
        second = process_provider_webhook(
            db,
            event=paid_event(payment),
            now_factory=lambda: paid_at,
        )

        assert first.reason is ProviderWebhookReason.APPLIED
        assert second.reason is ProviderWebhookReason.DUPLICATE
        assert db.get(CommerceOrder, order.id).status is CommerceOrderStatus.PAID
        assert db.scalar(select(func.count()).select_from(CommercePurchase)) == 1
        assert db.scalar(select(func.count()).select_from(RentalEntitlement)) == 1
        entitlement = db.scalar(select(RentalEntitlement))
        assert entitlement is not None
        starts_at = entitlement.starts_at.replace(tzinfo=timezone.utc)
        expires_at = entitlement.expires_at.replace(tzinfo=timezone.utc)
        assert starts_at == paid_at
        assert expires_at == paid_at + timedelta(days=30)


def test_direct_retry_is_idempotent_and_catalog_change_does_not_change_snapshot() -> None:
    paid_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with make_session() as db:
        customer = seed_customer(db, "retry-rental")
        order, _, _, offer = seed_order(
            db,
            customer=customer,
            payment_status=CommercePaymentStatus.PAID,
            paid_at=paid_at,
        )
        offer.duration_days = 90
        db.commit()

        first = grant_paid_rental_entitlements(db, order=order)
        second = grant_paid_rental_entitlements(db, order=order)
        db.commit()

        assert [row.id for row in first] == [row.id for row in second]
        assert first[0].duration_days == 30
        assert first[0].expires_at.replace(tzinfo=timezone.utc) == paid_at + timedelta(
            days=30
        )
        assert db.scalar(select(func.count()).select_from(CommercePurchase)) == 1
        assert db.scalar(select(func.count()).select_from(RentalEntitlement)) == 1


def test_second_paid_rental_creates_a_separate_unmerged_entitlement() -> None:
    with make_session() as db:
        customer = seed_customer(db, "repeat-customer")
        first_order, _, _, _ = seed_order(
            db,
            customer=customer,
            payment_status=CommercePaymentStatus.PAID,
        )
        second_order, _, _, _ = seed_order(
            db,
            customer=customer,
            payment_status=CommercePaymentStatus.PAID,
        )

        first = grant_paid_rental_entitlements(db, order=first_order)[0]
        second = grant_paid_rental_entitlements(db, order=second_order)[0]
        db.commit()

        assert first.purchase_id != second.purchase_id
        assert first.entitlement_reference != second.entitlement_reference
        assert db.scalar(select(func.count()).select_from(CommercePurchase)) == 2
        assert db.scalar(select(func.count()).select_from(RentalEntitlement)) == 2


def test_historical_rental_without_duration_snapshot_fails_closed() -> None:
    with make_session() as db:
        customer = seed_customer(db, "legacy-rental")
        order, _, item, _ = seed_order(
            db,
            customer=customer,
            payment_status=CommercePaymentStatus.PAID,
        )
        item.duration_days = None
        db.commit()

        with pytest.raises(RentalEntitlementConflictError, match="duration_days"):
            grant_paid_rental_entitlements(db, order=order)

        assert db.scalar(select(func.count()).select_from(CommercePurchase)) == 0
        assert db.scalar(select(func.count()).select_from(RentalEntitlement)) == 0


def test_malformed_rental_rolls_back_the_entire_paid_webhook_transaction() -> None:
    with make_session() as db:
        customer = seed_customer(db, "atomic-rental")
        order, payment, item, _ = seed_order(db, customer=customer)
        item.duration_days = None
        db.commit()

        with pytest.raises(RentalEntitlementConflictError, match="duration_days"):
            process_provider_webhook(db, event=paid_event(payment, "atomic-paid"))
        db.rollback()

        assert db.get(CommercePayment, payment.id).status is CommercePaymentStatus.PENDING
        assert db.get(CommerceOrder, order.id).status is CommerceOrderStatus.AWAITING_PAYMENT
        assert db.scalar(select(func.count()).select_from(CommercePurchase)) == 0
        assert db.scalar(select(func.count()).select_from(RentalEntitlement)) == 0
        assert db.scalar(select(func.count()).select_from(CommercePaymentWebhookEvent)) == 0


def test_source_offer_does_not_receive_rental_entitlement() -> None:
    with make_session() as db:
        customer = seed_customer(db, "source-only")
        order, _, _, _ = seed_order(
            db,
            customer=customer,
            offer_type=ProductOfferType.SOURCE,
            payment_status=CommercePaymentStatus.PAID,
            duration_days=None,
        )

        assert grant_paid_rental_entitlements(db, order=order) == []
        assert db.scalar(select(func.count()).select_from(CommercePurchase)) == 0


def test_effective_expiry_and_optional_persistence_are_scheduler_independent() -> None:
    paid_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with make_session() as db:
        customer = seed_customer(db, "expiry-rental")
        order, _, _, _ = seed_order(
            db,
            customer=customer,
            payment_status=CommercePaymentStatus.PAID,
            paid_at=paid_at,
        )
        entitlement = grant_paid_rental_entitlements(db, order=order)[0]
        db.commit()
        after_expiry = paid_at + timedelta(days=31)

        assert entitlement.status is RentalEntitlementStatus.ACTIVE
        assert (
            effective_rental_status(entitlement, now=after_expiry)
            is RentalEntitlementStatus.EXPIRED
        )
        assert expire_due_rental_entitlements(db, now=after_expiry) == 1
        assert expire_due_rental_entitlements(db, now=after_expiry) == 0
        assert db.get(RentalEntitlement, entitlement.id).status is RentalEntitlementStatus.EXPIRED


def test_effective_status_boundary_before_at_and_after_expiry() -> None:
    paid_at = datetime(2026, 2, 1, 10, 15, tzinfo=timezone.utc)
    with make_session() as db:
        customer = seed_customer(db, "boundary-rental")
        order, _, _, _ = seed_order(
            db,
            customer=customer,
            payment_status=CommercePaymentStatus.PAID,
            paid_at=paid_at,
        )
        entitlement = grant_paid_rental_entitlements(db, order=order)[0]
        db.commit()
        expiry = paid_at + timedelta(days=30)

        assert (
            effective_rental_status(
                entitlement,
                now=expiry - timedelta(microseconds=1),
            )
            is RentalEntitlementStatus.ACTIVE
        )
        assert (
            effective_rental_status(entitlement, now=expiry)
            is RentalEntitlementStatus.EXPIRED
        )
        assert (
            effective_rental_status(
                entitlement,
                now=expiry + timedelta(microseconds=1),
            )
            is RentalEntitlementStatus.EXPIRED
        )
        with pytest.raises(RentalEntitlementConflictError, match="timezone-aware"):
            effective_rental_status(entitlement, now=datetime(2026, 3, 1))


def test_customer_api_is_owned_opaque_and_effectively_expired() -> None:
    paid_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with make_session() as db:
        customer_a = seed_customer(db, "rental-a")
        customer_b = seed_customer(db, "rental-b")
        order, _, _, _ = seed_order(
            db,
            customer=customer_b,
            payment_status=CommercePaymentStatus.PAID,
            paid_at=paid_at,
        )
        entitlement = grant_paid_rental_entitlements(db, order=order)[0]
        db.commit()
        _, token_a, _ = create_customer_session(db, customer_a)
        _, token_b, _ = create_customer_session(db, customer_b)
        client = make_client(db)

        foreign = client.get(
            f"/api/v1/customer/rentals/{entitlement.entitlement_reference}",
            headers={"Cookie": f"viralinmas_customer_session={token_a}"},
        )
        owned = client.get(
            f"/api/v1/customer/rentals/{entitlement.entitlement_reference}",
            headers={"Cookie": f"viralinmas_customer_session={token_b}"},
        )

        assert foreign.status_code == 404
        assert owned.status_code == 200
        data = owned.json()["data"]
        assert entitlement.entitlement_reference.startswith("RNT-")
        assert len(entitlement.entitlement_reference) == 24
        assert data["entitlement_status"] == "EXPIRED"
        assert data["duration_days"] == 30
        assert "id" not in data
        assert "provider" not in owned.text.lower()
        assert "credential" not in owned.text.lower()
        assert "provision" not in owned.text.lower()


def test_customer_has_no_rental_self_grant_or_duration_endpoint() -> None:
    with make_session() as db:
        customer = seed_customer(db, "no-self-rental")
        db.commit()
        _, token, _ = create_customer_session(db, customer)
        client = make_client(db)

        response = client.post(
            "/api/v1/customer/rentals",
            headers={"Cookie": f"viralinmas_customer_session={token}"},
            json={"duration_days": 3650, "order_reference": "ORD-CLIENT"},
        )

        assert response.status_code == 405
        assert db.scalar(select(func.count()).select_from(RentalEntitlement)) == 0


def test_malformed_public_reference_returns_owned_not_found() -> None:
    with make_session() as db:
        customer = seed_customer(db, "malformed-rental")
        db.commit()
        _, token, _ = create_customer_session(db, customer)
        client = make_client(db)

        response = client.get(
            "/api/v1/customer/rentals/1",
            headers={"Cookie": f"viralinmas_customer_session={token}"},
        )

        assert response.status_code == 404


def test_database_rejects_duplicate_rental_entitlement_per_purchase() -> None:
    with make_session() as db:
        customer_a = seed_customer(db, "constraint-a")
        order, _, _, _ = seed_order(
            db,
            customer=customer_a,
            payment_status=CommercePaymentStatus.PAID,
        )
        canonical = grant_paid_rental_entitlements(db, order=order)[0]
        db.commit()

        db.add(
            RentalEntitlement(
                entitlement_reference="RNT-11111111111111111111",
                purchase_id=canonical.purchase_id,
                customer_id=canonical.customer_id,
                order_id=canonical.order_id,
                product_id=canonical.product_id,
                plan_id=canonical.plan_id,
                offer_id=canonical.offer_id,
                duration_days=canonical.duration_days,
                starts_at=canonical.starts_at,
                expires_at=canonical.expires_at,
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()


def test_database_rejects_rental_entitlement_purchase_customer_mismatch() -> None:
    with make_session() as db:
        customer_a = seed_customer(db, "customer-fk-a")
        customer_b = seed_customer(db, "customer-fk-b")
        order, payment, item, _ = seed_order(
            db,
            customer=customer_a,
            payment_status=CommercePaymentStatus.PAID,
        )
        purchase = CommercePurchase(
            purchase_reference="PUR-CUSTOMER-000000000001",
            customer_id=customer_a.id,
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
        db.add(
            RentalEntitlement(
                entitlement_reference="RNT-33333333333333333333",
                purchase_id=purchase.id,
                customer_id=customer_b.id,
                order_id=purchase.order_id,
                product_id=purchase.product_id,
                plan_id=purchase.plan_id,
                offer_id=purchase.offer_id,
                duration_days=30,
                starts_at=payment.paid_at,
                expires_at=payment.paid_at + timedelta(days=30),
            )
        )

        with pytest.raises(IntegrityError):
            db.flush()


def test_database_rejects_rental_purchase_commerce_identity_mismatch() -> None:
    with make_session() as db:
        customer = seed_customer(db, "identity-rental")
        order_a, payment_a, item_a, _ = seed_order(
            db,
            customer=customer,
            payment_status=CommercePaymentStatus.PAID,
        )
        order_b, _, item_b, _ = seed_order(
            db,
            customer=customer,
            payment_status=CommercePaymentStatus.PAID,
        )
        purchase = CommercePurchase(
            purchase_reference="PUR-IDENTITY-000000000001",
            customer_id=customer.id,
            order_id=order_a.id,
            order_item_id=item_a.id,
            payment_id=payment_a.id,
            product_id=item_a.product_id,
            plan_id=item_a.plan_id,
            offer_id=item_a.offer_id,
            purchased_at=payment_a.paid_at,
        )
        db.add(purchase)
        db.flush()
        db.add(
            RentalEntitlement(
                entitlement_reference="RNT-22222222222222222222",
                purchase_id=purchase.id,
                customer_id=customer.id,
                order_id=order_b.id,
                product_id=item_b.product_id,
                plan_id=item_b.plan_id,
                offer_id=item_b.offer_id,
                duration_days=30,
                starts_at=payment_a.paid_at,
                expires_at=payment_a.paid_at + timedelta(days=30),
            )
        )

        with pytest.raises(IntegrityError):
            db.flush()
