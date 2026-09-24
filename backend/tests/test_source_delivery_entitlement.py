import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import JSON, MetaData, create_engine, event, func, select, text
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
    SourceArtifactRelease,
    SourceArtifactReleaseStatus,
    SourceDeliveryEntitlement,
    SourceDeliveryEntitlementRelease,
)
from app.services.commerce_payment_webhook_service import (
    NEUTRAL_PAID,
    ProviderWebhookEvent,
    ProviderWebhookReason,
    process_provider_webhook,
)
from app.services.customer_session_service import create_customer_session
from app.services.source_artifact_storage import (
    SourceArtifactDownload,
    get_source_artifact_storage,
)
from app.services.source_delivery_service import (
    SourceArtifactMetadataError,
    SourceDeliveryConflictError,
    create_source_artifact_release,
    grant_paid_source_entitlements,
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
    SourceDeliveryEntitlement,
    SourceArtifactRelease,
    SourceDeliveryEntitlementRelease,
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
        telegram_user_id=9_700_000_000 + _sequence[0],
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
    offer_type: ProductOfferType = ProductOfferType.SOURCE,
    payment_status: CommercePaymentStatus = CommercePaymentStatus.PENDING,
) -> tuple[
    CommerceOrder,
    CommercePayment,
    Product,
    ProductPlan,
    ProductOffer,
]:
    _sequence[0] += 1
    suffix = _sequence[0]
    product = Product(slug=f"source-product-{suffix}", name="Source Product")
    db.add(product)
    db.flush()
    plan = ProductPlan(
        product_id=product.id,
        code="PRO",
        slug=f"pro-{suffix}",
        name="Pro",
        is_active=True,
    )
    db.add(plan)
    db.flush()
    offer = ProductOffer(
        plan_id=plan.id,
        slug=f"source-offer-{suffix}",
        name="Source Code" if offer_type is ProductOfferType.SOURCE else "Rental",
        offer_type=offer_type,
        duration_days=30 if offer_type is ProductOfferType.RENTAL else None,
        price=250_000,
        is_active=True,
    )
    db.add(offer)
    db.flush()
    order = CommerceOrder(
        order_reference=f"ORD-{'A' * 16}{suffix:04d}",
        customer_id=customer.id,
        status=(
            CommerceOrderStatus.PAID
            if payment_status is CommercePaymentStatus.PAID
            else CommerceOrderStatus.AWAITING_PAYMENT
        ),
        currency="IDR",
        subtotal_amount=250_000,
        total_amount=250_000,
        request_id=f"source-order-{suffix}",
        submitted_at=datetime.now(timezone.utc),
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
            offer_type=offer_type.value,
            quantity=1,
            unit_amount=250_000,
            line_total=250_000,
        )
    )
    payment = CommercePayment(
        payment_reference=f"PAY-{'B' * 16}{suffix:04d}",
        order_id=order.id,
        request_id=f"source-payment-{suffix}",
        provider_code="DOKU_CHECKOUT_SANDBOX",
        provider_payment_id=f"PAY-{'B' * 16}{suffix:04d}",
        amount=250_000,
        currency="IDR",
        status=payment_status,
        paid_at=(
            datetime.now(timezone.utc)
            if payment_status is CommercePaymentStatus.PAID
            else None
        ),
    )
    db.add(payment)
    db.commit()
    return order, payment, product, plan, offer


def register_release(
    db: Session,
    *,
    product: Product,
    plan: ProductPlan,
    artifact_reference: str = "source-product-pro-v1",
) -> SourceArtifactRelease:
    release, _ = create_source_artifact_release(
        db,
        product_id=product.id,
        plan_id=plan.id,
        version="1.0.0",
        artifact_reference=artifact_reference,
        checksum_sha256="a" * 64,
        released_at=datetime.now(timezone.utc) - timedelta(days=1),
    )
    return release


def order_item(db: Session, order: CommerceOrder) -> CommerceOrderItem:
    item = db.scalar(
        select(CommerceOrderItem).where(CommerceOrderItem.order_id == order.id)
    )
    assert item is not None
    return item


def direct_purchase(
    db: Session,
    *,
    customer_id: int,
    order_id: int,
    item: CommerceOrderItem,
    payment_id: int,
    product_id: int | None = None,
    plan_id: int | None = None,
    offer_id: int | None = None,
) -> CommercePurchase:
    _sequence[0] += 1
    purchase = CommercePurchase(
        purchase_reference=f"PUR-DIRECT-{_sequence[0]:08d}",
        customer_id=customer_id,
        order_id=order_id,
        order_item_id=item.id,
        payment_id=payment_id,
        product_id=product_id if product_id is not None else item.product_id,
        plan_id=plan_id if plan_id is not None else item.plan_id,
        offer_id=offer_id if offer_id is not None else item.offer_id,
        purchased_at=datetime.now(timezone.utc),
    )
    db.add(purchase)
    return purchase


def paid_event(payment: CommercePayment, event_id: str = "source-paid-1"):
    return ProviderWebhookEvent(
        provider_code="DOKU_CHECKOUT_SANDBOX",
        provider_event_id=event_id,
        provider_reference=payment.payment_reference,
        status=NEUTRAL_PAID,
        raw_status="SUCCESS",
        amount=payment.amount,
        currency=payment.currency,
        payload_digest="c" * 64,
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


def test_unpaid_order_cannot_receive_entitlement() -> None:
    with make_session() as db:
        customer = seed_customer(db, "unpaid")
        order, _, _, _, _ = seed_order(db, customer=customer)

        with pytest.raises(SourceDeliveryConflictError, match="belum canonical PAID"):
            grant_paid_source_entitlements(db, order=order)

        assert db.scalar(select(func.count()).select_from(CommercePurchase)) == 0
        assert (
            db.scalar(select(func.count()).select_from(SourceDeliveryEntitlement))
            == 0
        )


def test_verified_paid_source_webhook_grants_exactly_once() -> None:
    with make_session() as db:
        customer = seed_customer(db, "paid")
        order, payment, product, plan, _ = seed_order(db, customer=customer)
        register_release(db, product=product, plan=plan)
        paid_at = datetime.now(timezone.utc)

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


def test_direct_grant_retry_is_idempotent() -> None:
    with make_session() as db:
        customer = seed_customer(db, "retry")
        order, _, product, plan, _ = seed_order(
            db, customer=customer, payment_status=CommercePaymentStatus.PAID
        )
        register_release(db, product=product, plan=plan)

        first = grant_paid_source_entitlements(db, order=order)
        second = grant_paid_source_entitlements(db, order=order)
        db.commit()

        assert [row.id for row in first] == [row.id for row in second]
        assert db.scalar(select(func.count()).select_from(CommercePurchase)) == 1
        assert (
            db.scalar(select(func.count()).select_from(SourceDeliveryEntitlement))
            == 1
        )


def test_customer_cannot_access_another_customer_entitlement() -> None:
    with make_session() as db:
        customer_a = seed_customer(db, "customer_a")
        customer_b = seed_customer(db, "customer_b")
        order, _, product, plan, _ = seed_order(
            db, customer=customer_b, payment_status=CommercePaymentStatus.PAID
        )
        release = register_release(db, product=product, plan=plan)
        entitlement = grant_paid_source_entitlements(db, order=order)[0]
        db.commit()
        _, token_a, _ = create_customer_session(db, customer_a)
        client = make_client(db)

        listed = client.get(
            "/api/v1/customer/entitlements",
            headers={"Cookie": f"viralinmas_customer_session={token_a}"},
        )
        detail = client.get(
            f"/api/v1/customer/entitlements/{entitlement.entitlement_reference}",
            headers={"Cookie": f"viralinmas_customer_session={token_a}"},
        )
        download = client.get(
            "/api/v1/customer/entitlements/"
            f"{entitlement.entitlement_reference}/releases/"
            f"{release.release_reference}/download",
            headers={"Cookie": f"viralinmas_customer_session={token_a}"},
        )

        assert listed.status_code == 200
        assert listed.json()["data"] == []
        assert detail.status_code == 404
        assert download.status_code == 404


def test_retired_artifact_is_not_newly_granted_or_downloaded() -> None:
    with make_session() as db:
        customer = seed_customer(db, "retired")
        order, _, product, plan, _ = seed_order(
            db, customer=customer, payment_status=CommercePaymentStatus.PAID
        )
        release = register_release(db, product=product, plan=plan)
        release.status = SourceArtifactReleaseStatus.RETIRED
        db.commit()

        entitlement = grant_paid_source_entitlements(db, order=order)[0]
        db.commit()
        _, token, _ = create_customer_session(db, customer)
        client = make_client(db)
        headers = {"Cookie": f"viralinmas_customer_session={token}"}

        detail = client.get(
            f"/api/v1/customer/entitlements/{entitlement.entitlement_reference}",
            headers=headers,
        )
        download = client.get(
            "/api/v1/customer/entitlements/"
            f"{entitlement.entitlement_reference}/releases/"
            f"{release.release_reference}/download",
            headers=headers,
        )

        assert detail.status_code == 200
        assert detail.json()["data"]["releases"] == []
        assert download.status_code == 404
        assert (
            db.scalar(
                select(func.count()).select_from(SourceDeliveryEntitlementRelease)
            )
            == 0
        )


@pytest.mark.parametrize(
    "artifact_reference",
    (
        "",
        "../source.zip",
        r"..\source.zip",
        "/absolute",
        r"C:\path",
        "file://source.zip",
        "https://example.invalid/source.zip",
        "folder/source.zip",
        r"folder\source.zip",
        "folder//source.zip",
        "%2e%2e%2fsource.zip",
        ".hidden",
    ),
)
def test_invalid_or_path_traversal_artifact_reference_is_rejected(
    artifact_reference: str,
) -> None:
    with make_session() as db:
        customer = seed_customer(db, "path")
        _, _, product, plan, _ = seed_order(db, customer=customer)

        with pytest.raises(SourceArtifactMetadataError):
            register_release(
                db,
                product=product,
                plan=plan,
                artifact_reference=artifact_reference,
            )


def test_customer_metadata_excludes_internal_artifact_reference_and_secrets() -> None:
    with make_session() as db:
        customer = seed_customer(db, "metadata")
        order, _, product, plan, _ = seed_order(
            db, customer=customer, payment_status=CommercePaymentStatus.PAID
        )
        internal_reference = "private-storage-object-v1"
        register_release(
            db,
            product=product,
            plan=plan,
            artifact_reference=internal_reference,
        )
        entitlement = grant_paid_source_entitlements(db, order=order)[0]
        db.commit()
        _, token, _ = create_customer_session(db, customer)
        client = make_client(db)

        response = client.get(
            f"/api/v1/customer/entitlements/{entitlement.entitlement_reference}",
            headers={"Cookie": f"viralinmas_customer_session={token}"},
        )

        assert response.status_code == 200
        text = response.text
        assert internal_reference not in text
        assert "artifact_reference" not in text
        assert "path" not in response.json()["data"]["releases"][0]
        assert "secret" not in text.lower()
        assert response.json()["data"]["releases"][0]["download_available"] is False
        assert response.json()["data"]["releases"][0]["download_url"] is None


def test_active_release_download_fails_closed_without_storage_adapter() -> None:
    with make_session() as db:
        customer = seed_customer(db, "no_storage")
        order, _, product, plan, _ = seed_order(
            db, customer=customer, payment_status=CommercePaymentStatus.PAID
        )
        release = register_release(db, product=product, plan=plan)
        entitlement = grant_paid_source_entitlements(db, order=order)[0]
        db.commit()
        _, token, _ = create_customer_session(db, customer)
        client = make_client(db)

        response = client.get(
            "/api/v1/customer/entitlements/"
            f"{entitlement.entitlement_reference}/releases/"
            f"{release.release_reference}/download",
            headers={"Cookie": f"viralinmas_customer_session={token}"},
        )

        assert response.status_code == 503
        assert "path" not in response.text.lower()
        assert "secret" not in response.text.lower()


def test_rental_purchase_does_not_receive_source_entitlement() -> None:
    with make_session() as db:
        customer = seed_customer(db, "rental")
        order, _, _, _, _ = seed_order(
            db,
            customer=customer,
            offer_type=ProductOfferType.RENTAL,
            payment_status=CommercePaymentStatus.PAID,
        )

        granted = grant_paid_source_entitlements(db, order=order)
        db.commit()

        assert granted == []
        assert db.scalar(select(func.count()).select_from(CommercePurchase)) == 0
        assert (
            db.scalar(select(func.count()).select_from(SourceDeliveryEntitlement))
            == 0
        )


def test_customer_has_no_entitlement_self_grant_endpoint() -> None:
    with make_session() as db:
        customer = seed_customer(db, "no_self_grant")
        db.commit()
        _, token, _ = create_customer_session(db, customer)
        client = make_client(db)

        response = client.post(
            "/api/v1/customer/entitlements",
            headers={"Cookie": f"viralinmas_customer_session={token}"},
            json={"order_reference": "ORD-CLIENT-CONTROLLED"},
        )

        assert response.status_code == 405
        assert db.scalar(select(func.count()).select_from(CommercePurchase)) == 0


def test_database_rejects_purchase_item_from_another_order() -> None:
    with make_session() as db:
        customer = seed_customer(db, "db_item_order")
        order_a, _, _, _, _ = seed_order(
            db, customer=customer, payment_status=CommercePaymentStatus.PAID
        )
        order_b, payment_b, _, _, _ = seed_order(
            db, customer=customer, payment_status=CommercePaymentStatus.PAID
        )
        item_a = order_item(db, order_a)
        direct_purchase(
            db,
            customer_id=customer.id,
            order_id=order_b.id,
            item=item_a,
            payment_id=payment_b.id,
        )

        with pytest.raises(IntegrityError):
            db.flush()


def test_database_rejects_purchase_customer_from_another_order() -> None:
    with make_session() as db:
        customer_a = seed_customer(db, "db_order_customer_a")
        customer_b = seed_customer(db, "db_order_customer_b")
        order_a, payment_a, _, _, _ = seed_order(
            db, customer=customer_a, payment_status=CommercePaymentStatus.PAID
        )
        direct_purchase(
            db,
            customer_id=customer_b.id,
            order_id=order_a.id,
            item=order_item(db, order_a),
            payment_id=payment_a.id,
        )

        with pytest.raises(IntegrityError):
            db.flush()


def test_database_rejects_purchase_payment_from_another_order() -> None:
    with make_session() as db:
        customer = seed_customer(db, "db_payment_order")
        order_a, _, _, _, _ = seed_order(
            db, customer=customer, payment_status=CommercePaymentStatus.PAID
        )
        _, payment_b, _, _, _ = seed_order(
            db, customer=customer, payment_status=CommercePaymentStatus.PAID
        )
        direct_purchase(
            db,
            customer_id=customer.id,
            order_id=order_a.id,
            item=order_item(db, order_a),
            payment_id=payment_b.id,
        )

        with pytest.raises(IntegrityError):
            db.flush()


def test_database_rejects_entitlement_customer_mismatch() -> None:
    with make_session() as db:
        customer_a = seed_customer(db, "db_entitlement_customer_a")
        customer_b = seed_customer(db, "db_entitlement_customer_b")
        order_a, payment_a, _, _, _ = seed_order(
            db, customer=customer_a, payment_status=CommercePaymentStatus.PAID
        )
        item_a = order_item(db, order_a)
        purchase = direct_purchase(
            db,
            customer_id=customer_a.id,
            order_id=order_a.id,
            item=item_a,
            payment_id=payment_a.id,
        )
        db.flush()
        db.add(
            SourceDeliveryEntitlement(
                entitlement_reference="ENT-11111111111111111111",
                purchase_id=purchase.id,
                customer_id=customer_b.id,
                order_id=purchase.order_id,
                product_id=purchase.product_id,
                plan_id=purchase.plan_id,
                offer_id=purchase.offer_id,
                granted_at=datetime.now(timezone.utc),
            )
        )

        with pytest.raises(IntegrityError):
            db.flush()


def test_database_rejects_entitlement_product_plan_mismatch() -> None:
    with make_session() as db:
        customer = seed_customer(db, "db_entitlement_product")
        order_a, payment_a, _, _, _ = seed_order(
            db, customer=customer, payment_status=CommercePaymentStatus.PAID
        )
        order_b, _, _, _, _ = seed_order(
            db, customer=customer, payment_status=CommercePaymentStatus.PAID
        )
        item_a = order_item(db, order_a)
        item_b = order_item(db, order_b)
        purchase = direct_purchase(
            db,
            customer_id=customer.id,
            order_id=order_a.id,
            item=item_a,
            payment_id=payment_a.id,
        )
        db.flush()
        db.add(
            SourceDeliveryEntitlement(
                entitlement_reference="ENT-22222222222222222222",
                purchase_id=purchase.id,
                customer_id=purchase.customer_id,
                order_id=purchase.order_id,
                product_id=item_b.product_id,
                plan_id=item_b.plan_id,
                offer_id=item_b.offer_id,
                granted_at=datetime.now(timezone.utc),
            )
        )

        with pytest.raises(IntegrityError):
            db.flush()


def test_database_rejects_cross_product_release_grant() -> None:
    with make_session() as db:
        customer = seed_customer(db, "db_release_grant")
        order_a, _, product_a, plan_a, _ = seed_order(
            db, customer=customer, payment_status=CommercePaymentStatus.PAID
        )
        _, _, product_b, plan_b, _ = seed_order(
            db, customer=customer, payment_status=CommercePaymentStatus.PAID
        )
        entitlement = grant_paid_source_entitlements(db, order=order_a)[0]
        release_b = register_release(
            db,
            product=product_b,
            plan=plan_b,
            artifact_reference="different-product-v1",
        )
        db.add(
            SourceDeliveryEntitlementRelease(
                entitlement_id=entitlement.id,
                release_id=release_b.id,
                product_id=product_a.id,
                plan_id=plan_a.id,
                granted_at=datetime.now(timezone.utc),
            )
        )

        with pytest.raises(IntegrityError):
            db.flush()


def test_corrupt_cross_customer_chain_fails_closed_before_storage() -> None:
    class RecordingStorage:
        def __init__(self) -> None:
            self.calls = 0

        def open_download(self, *, artifact_reference, checksum_sha256):
            self.calls += 1
            return SourceArtifactDownload(chunks=[b"unexpected"], content_length=10)

    with make_session() as db:
        customer_a = seed_customer(db, "defense_customer_a")
        customer_b = seed_customer(db, "defense_customer_b")
        order, _, product, plan, _ = seed_order(
            db, customer=customer_a, payment_status=CommercePaymentStatus.PAID
        )
        release = register_release(db, product=product, plan=plan)
        entitlement = grant_paid_source_entitlements(db, order=order)[0]
        db.commit()

        # Simulate impossible legacy/manual corruption by bypassing SQLite FK
        # enforcement. Public reads must still validate the complete chain.
        db.execute(text("PRAGMA foreign_keys=OFF"))
        db.execute(
            text(
                "UPDATE source_delivery_entitlements "
                "SET customer_id = :customer_id WHERE id = :entitlement_id"
            ),
            {"customer_id": customer_b.id, "entitlement_id": entitlement.id},
        )
        db.commit()
        db.expire_all()

        _, token_b, _ = create_customer_session(db, customer_b)
        storage = RecordingStorage()
        app.dependency_overrides[get_source_artifact_storage] = lambda: storage
        client = make_client(db)
        headers = {"Cookie": f"viralinmas_customer_session={token_b}"}

        detail = client.get(
            f"/api/v1/customer/entitlements/{entitlement.entitlement_reference}",
            headers=headers,
        )
        download = client.get(
            "/api/v1/customer/entitlements/"
            f"{entitlement.entitlement_reference}/releases/"
            f"{release.release_reference}/download",
            headers=headers,
        )

        assert detail.status_code == 404
        assert download.status_code == 404
        assert storage.calls == 0
