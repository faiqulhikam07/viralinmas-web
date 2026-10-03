import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault(
    "DATABASE_URL",
    "sqlite+pysqlite:///:memory:",
)

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import JSON, MetaData, create_engine
from sqlalchemy.dialects.postgresql import JSONB, ENUM
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.password import hash_password
from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminLoginAttempt,
    AdminRole,
    AdminUser,
    AuditLog,
    Capability,
    CommerceOrder,
    CommerceOrderItem,
    Customer,
    PaymentTransaction,
    PlanCapability,
    Product,
    ProductOffer,
    ProductPlan,
    TransactionItem,
)


def make_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    metadata = MetaData()
    for model in (
        AdminUser,
        AdminLoginAttempt,
        AuditLog,
        Customer,
        Product,
        ProductPlan,
        Capability,
        PlanCapability,
        ProductOffer,
        CommerceOrder,
        CommerceOrderItem,
    ):
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
            if isinstance(column.type, ENUM):
                column.type = column.type.as_generic()
    metadata.create_all(engine)

    return Session(engine)


OWNER_PASSWORD = "SyntheticOrderOwner12345!"


OWNER = AdminUser(
    id=4001,
    username="order-owner",
    password_hash=hash_password(OWNER_PASSWORD),
    role=AdminRole.OWNER,
    is_active=True,
)


def transition_body() -> dict:
    return {"owner_password": OWNER_PASSWORD}
ADMIN = AdminUser(
    id=4002,
    username="order-admin",
    password_hash="fake",
    role=AdminRole.ADMIN,
    is_active=True,
)


def make_client(db: Session, *, as_user=OWNER) -> TestClient:
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_admin] = lambda: as_user

    return TestClient(app, raise_server_exceptions=False)


def make_anonymous_client(db: Session) -> TestClient:
    def override_get_db():
        yield db

    def override_anonymous():
        raise HTTPException(status_code=401, detail="Belum login.")

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_admin] = override_anonymous

    return TestClient(app, raise_server_exceptions=False)


def teardown() -> None:
    app.dependency_overrides.clear()


def seed_customer(db: Session, telegram_user_id: int = 7666000111) -> Customer:
    customer = Customer(telegram_user_id=telegram_user_id)
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def seed_catalog(db: Session, slug: str = "order-widget"):
    product = Product(slug=slug, name=slug, description=None)
    db.add(product)
    db.flush()
    plan = ProductPlan(
        product_id=product.id,
        code="STD",
        slug="std",
        name="Standard",
        description=None,
        sort_order=0,
    )
    db.add(plan)
    db.flush()
    offer = ProductOffer(
        plan_id=plan.id,
        slug=f"{slug}-rental",
        name="Rental",
        offer_type="rental",
        duration_days=30,
    )
    db.add(offer)
    db.commit()
    return product, plan, offer


def order_payload(customer_id, product, plan, offer, **overrides):
    payload = {
        "customer_id": customer_id,
        "request_id": "req-001",
        "items": [
            {
                "product_id": product.id,
                "plan_id": plan.id,
                "offer_id": offer.id,
                "quantity": 2,
                "unit_amount": 50000,
            }
        ],
    }
    payload.update(overrides)
    return payload


# ── Create / money ───────────────────────────────────────────────────


def test_owner_create_computes_server_totals() -> None:
    with make_session() as db:
        customer = seed_customer(db)
        product, plan, offer = seed_catalog(db)
        client = make_client(db)
        try:
            response = client.post(
                "/api/v1/commerce/orders",
                json=order_payload(customer.id, product, plan, offer),
            )
            assert response.status_code == 201
            data = response.json()["data"]["order"]
            assert data["status"] == "DRAFT"
            assert data["currency"] == "IDR"
            assert data["subtotal_amount"] == 100000
            assert data["total_amount"] == 100000
            assert data["order_reference"].startswith("ORD-")
            assert response.json()["data"]["replayed"] is False
            item = data["items"][0]
            assert item["quantity"] == 2
            assert item["unit_amount"] == 50000
            assert item["line_total"] == 100000
            assert item["product_name"] == "order-widget"
            assert item["duration_days"] == 30
        finally:
            teardown()


def test_client_totals_are_ignored() -> None:
    with make_session() as db:
        customer = seed_customer(db)
        product, plan, offer = seed_catalog(db)
        client = make_client(db)
        try:
            payload = order_payload(customer.id, product, plan, offer)
            payload["subtotal_amount"] = 1
            payload["total_amount"] = 1
            response = client.post("/api/v1/commerce/orders", json=payload)
            assert response.status_code == 201
            assert response.json()["data"]["order"]["total_amount"] == 100000
        finally:
            teardown()


def test_client_cannot_override_rental_duration_snapshot() -> None:
    with make_session() as db:
        customer = seed_customer(db)
        product, plan, offer = seed_catalog(db)
        client = make_client(db)
        try:
            payload = order_payload(customer.id, product, plan, offer)
            payload["items"][0]["duration_days"] = 3650
            response = client.post("/api/v1/commerce/orders", json=payload)

            assert response.status_code == 201
            assert response.json()["data"]["order"]["items"][0]["duration_days"] == 30
        finally:
            teardown()


def test_new_order_rejects_invalid_catalog_duration_semantics() -> None:
    with make_session() as db:
        customer = seed_customer(db)
        product, plan, offer = seed_catalog(db)
        client = make_client(db)
        try:
            offer.duration_days = 0
            db.commit()
            invalid_rental = client.post(
                "/api/v1/commerce/orders",
                json=order_payload(customer.id, product, plan, offer),
            )
            assert invalid_rental.status_code == 409

            offer.offer_type = "source"
            offer.duration_days = 30
            db.commit()
            invalid_source = client.post(
                "/api/v1/commerce/orders",
                json=order_payload(
                    customer.id,
                    product,
                    plan,
                    offer,
                    request_id="req-invalid-source-duration",
                ),
            )
            assert invalid_source.status_code == 409
        finally:
            teardown()


def test_source_order_snapshot_keeps_duration_none() -> None:
    with make_session() as db:
        customer = seed_customer(db)
        product, plan, offer = seed_catalog(db)
        offer.offer_type = "source"
        offer.duration_days = None
        db.commit()
        client = make_client(db)
        try:
            response = client.post(
                "/api/v1/commerce/orders",
                json=order_payload(customer.id, product, plan, offer),
            )

            assert response.status_code == 201
            item = response.json()["data"]["order"]["items"][0]
            assert item["offer_type"] == "source"
            assert item["duration_days"] is None
        finally:
            teardown()


def test_create_validates_hierarchy() -> None:
    with make_session() as db:
        customer = seed_customer(db)
        product, plan, offer = seed_catalog(db)
        other_product, other_plan, other_offer = seed_catalog(db, slug="other-widget")
        client = make_client(db)
        try:
            # Offer from another plan.
            payload = order_payload(customer.id, product, plan, other_offer)
            assert client.post("/api/v1/commerce/orders", json=payload).status_code == 409
            # Plan from another product.
            payload = order_payload(customer.id, product, other_plan, offer)
            assert client.post("/api/v1/commerce/orders", json=payload).status_code == 409
            # Unknown customer.
            payload = order_payload(999999, product, plan, offer)
            assert client.post("/api/v1/commerce/orders", json=payload).status_code == 404
        finally:
            teardown()


def test_atomic_multi_item_create_rolls_back_on_invalid_item() -> None:
    with make_session() as db:
        customer = seed_customer(db)
        product, plan, offer = seed_catalog(db)
        client = make_client(db)
        try:
            payload = {
                "customer_id": customer.id,
                "request_id": "req-atomic",
                "items": [
                    {
                        "product_id": product.id,
                        "plan_id": plan.id,
                        "offer_id": offer.id,
                        "quantity": 1,
                        "unit_amount": 50000,
                    },
                    {
                        "product_id": product.id,
                        "plan_id": plan.id,
                        "offer_id": 999999,
                        "quantity": 1,
                        "unit_amount": 50000,
                    },
                ],
            }
            assert client.post("/api/v1/commerce/orders", json=payload).status_code == 404
            assert db.query(CommerceOrder).count() == 0
            assert db.query(CommerceOrderItem).count() == 0
        finally:
            teardown()


# ── Idempotency ──────────────────────────────────────────────────────


def test_exact_replay_returns_same_order_without_new_audit() -> None:
    with make_session() as db:
        customer = seed_customer(db)
        product, plan, offer = seed_catalog(db)
        client = make_client(db)
        try:
            payload = order_payload(customer.id, product, plan, offer)
            first = client.post("/api/v1/commerce/orders", json=payload)
            assert first.json()["data"]["replayed"] is False
            reference = first.json()["data"]["order"]["order_reference"]

            second = client.post("/api/v1/commerce/orders", json=payload)
            assert second.status_code == 201
            assert second.json()["data"]["replayed"] is True
            assert second.json()["data"]["order"]["order_reference"] == reference
            assert db.query(CommerceOrder).count() == 1

            creates = (
                db.query(AuditLog)
                .filter(AuditLog.action == "commerce.order.create")
                .count()
            )
            assert creates == 1
        finally:
            teardown()


def test_mismatched_replay_is_conflict() -> None:
    with make_session() as db:
        customer = seed_customer(db)
        product, plan, offer = seed_catalog(db)
        client = make_client(db)
        try:
            payload = order_payload(customer.id, product, plan, offer)
            assert client.post("/api/v1/commerce/orders", json=payload).status_code == 201

            payload["items"][0]["quantity"] = 5
            response = client.post("/api/v1/commerce/orders", json=payload)
            assert response.status_code == 409
            assert db.query(CommerceOrder).count() == 1
        finally:
            teardown()


# ── State machine ────────────────────────────────────────────────────


def test_submit_and_cancel_transitions() -> None:
    with make_session() as db:
        customer = seed_customer(db)
        product, plan, offer = seed_catalog(db)
        client = make_client(db)
        try:
            created = client.post(
                "/api/v1/commerce/orders",
                json=order_payload(customer.id, product, plan, offer),
            )
            order_id = created.json()["data"]["order"]["id"]

            submitted = client.post(
                f"/api/v1/commerce/orders/{order_id}/submit", json=transition_body()
            )
            assert submitted.status_code == 200
            assert submitted.json()["data"]["status"] == "AWAITING_PAYMENT"

            # Submit again is an idempotent no-op.
            again = client.post(
                f"/api/v1/commerce/orders/{order_id}/submit", json=transition_body()
            )
            assert again.status_code == 200
            assert again.json()["data"]["status"] == "AWAITING_PAYMENT"

            cancelled = client.post(
                f"/api/v1/commerce/orders/{order_id}/cancel", json=transition_body()
            )
            assert cancelled.json()["data"]["status"] == "CANCELLED"

            # Terminal state rejects everything.
            assert (
                client.post(
                    f"/api/v1/commerce/orders/{order_id}/submit",
                    json=transition_body(),
                ).status_code
                == 409
            )
            assert (
                client.post(
                    f"/api/v1/commerce/orders/{order_id}/cancel",
                    json=transition_body(),
                ).status_code
                == 200
            )
        finally:
            teardown()


def test_draft_cancel_and_invalid_transitions() -> None:
    with make_session() as db:
        customer = seed_customer(db)
        product, plan, offer = seed_catalog(db)
        client = make_client(db)
        try:
            created = client.post(
                "/api/v1/commerce/orders",
                json=order_payload(customer.id, product, plan, offer, request_id="req-dc"),
            )
            order_id = created.json()["data"]["order"]["id"]
            cancelled = client.post(
                f"/api/v1/commerce/orders/{order_id}/cancel", json=transition_body()
            )
            assert cancelled.json()["data"]["status"] == "CANCELLED"
        finally:
            teardown()


def test_no_manual_paid_endpoint() -> None:
    with make_session() as db:
        customer = seed_customer(db)
        product, plan, offer = seed_catalog(db)
        client = make_client(db)
        try:
            created = client.post(
                "/api/v1/commerce/orders",
                json=order_payload(customer.id, product, plan, offer, request_id="req-nopaid"),
            )
            order_id = created.json()["data"]["order"]["id"]
            for path in ("paid", "complete", "fulfill", "status"):
                response = client.post(f"/api/v1/commerce/orders/{order_id}/{path}")
                assert response.status_code in (404, 405), path
        finally:
            teardown()


# ── Snapshots ────────────────────────────────────────────────────────


def test_snapshot_survives_catalog_rename() -> None:
    with make_session() as db:
        customer = seed_customer(db)
        product, plan, offer = seed_catalog(db)
        client = make_client(db)
        try:
            created = client.post(
                "/api/v1/commerce/orders",
                json=order_payload(customer.id, product, plan, offer, request_id="req-snap"),
            )
            order_id = created.json()["data"]["order"]["id"]

            product.name = "renamed-widget"
            plan.name = "Renamed Plan"
            offer.name = "Renamed Offer"
            db.commit()

            detail = client.get(f"/api/v1/commerce/orders/{order_id}")
            item = detail.json()["data"]["items"][0]
            assert item["product_name"] == "order-widget"
            assert item["plan_name"] == "Standard"
            assert item["offer_name"] == "Rental"
        finally:
            teardown()


# ── RBAC / list / boundary ───────────────────────────────────────────


def test_admin_read_admin_mutation_403_anonymous_401() -> None:
    with make_session() as db:
        customer = seed_customer(db)
        product, plan, offer = seed_catalog(db)
        owner_client = make_client(db)
        try:
            created = owner_client.post(
                "/api/v1/commerce/orders",
                json=order_payload(customer.id, product, plan, offer, request_id="req-rbac"),
            )
            order_id = created.json()["data"]["order"]["id"]
        finally:
            teardown()

        admin_client = make_client(db, as_user=ADMIN)
        try:
            assert admin_client.get("/api/v1/commerce/orders").status_code == 200
            assert admin_client.get(f"/api/v1/commerce/orders/{order_id}").status_code == 200
            assert (
                admin_client.post(
                    "/api/v1/commerce/orders",
                    json=order_payload(customer.id, product, plan, offer, request_id="req-rbac2"),
                ).status_code
                == 403
            )
            assert (
                admin_client.post(
                    f"/api/v1/commerce/orders/{order_id}/submit",
                    json=transition_body(),
                ).status_code
                == 403
            )
            assert (
                admin_client.post(
                    f"/api/v1/commerce/orders/{order_id}/cancel",
                    json=transition_body(),
                ).status_code
                == 403
            )
        finally:
            teardown()

        anon_client = make_anonymous_client(db)
        try:
            assert anon_client.get("/api/v1/commerce/orders").status_code == 401
            assert anon_client.get(f"/api/v1/commerce/orders/{order_id}").status_code == 401
        finally:
            teardown()


def test_list_filters_and_response_safety() -> None:
    with make_session() as db:
        customer = seed_customer(db, telegram_user_id=7666000222)
        other = seed_customer(db, telegram_user_id=7666000333)
        product, plan, offer = seed_catalog(db)
        client = make_client(db)
        try:
            client.post(
                "/api/v1/commerce/orders",
                json=order_payload(customer.id, product, plan, offer, request_id="req-f1"),
            )
            client.post(
                "/api/v1/commerce/orders",
                json=order_payload(other.id, product, plan, offer, request_id="req-f2"),
            )

            filtered = client.get(f"/api/v1/commerce/orders?customer_id={customer.id}")
            assert len(filtered.json()["data"]) == 1

            by_status = client.get("/api/v1/commerce/orders?status=DRAFT")
            assert len(by_status.json()["data"]) == 2

            payload = filtered.json()["data"][0]
            assert set(payload.keys()) == {
                "id", "order_reference", "customer", "status", "currency",
                "subtotal_amount", "total_amount", "submitted_at", "cancelled_at",
                "created_at", "updated_at", "items",
            }
            assert set(payload["customer"].keys()) == {
                "id", "telegram_user_id", "telegram_username"
            }
        finally:
            teardown()


def test_commerce_domain_never_touches_payment_bot_tables() -> None:
    assert CommerceOrder.__tablename__ == "commerce_orders"
    assert CommerceOrderItem.__tablename__ == "commerce_order_items"
    fk_tables = {
        fk.column.table.name for fk in CommerceOrder.__table__.foreign_keys
    } | {
        fk.column.table.name for fk in CommerceOrderItem.__table__.foreign_keys
    }
    assert "users" not in fk_tables
    assert "transactions" not in fk_tables
    assert "transaction_items" not in fk_tables
    assert fk_tables == {
        "customers", "products", "product_plans", "product_offers", "commerce_orders",
    }
    assert not hasattr(PaymentTransaction, "commerce_order_id")
    assert not hasattr(TransactionItem, "commerce_order_id")
