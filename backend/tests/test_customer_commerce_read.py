import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault(
    "DATABASE_URL",
    "sqlite+pysqlite:///:memory:",
)

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import JSON, MetaData, create_engine
from sqlalchemy.dialects.postgresql import ENUM, JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.session import hash_session_token
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminRole,
    AdminSession,
    AdminUser,
    AuditLog,
    Capability,
    CommerceOrder,
    CommerceOrderItem,
    CommerceOrderStatus,
    CommercePayment,
    CommercePaymentStatus,
    Customer,
    CustomerSession,
    PlanCapability,
    Product,
    ProductOffer,
    ProductPlan,
)
from app.services import commerce_order_service as order_service
from app.services import commerce_payment_service as payment_service
from app.services.customer_session_service import create_customer_session


def make_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in (
        AdminUser,
        AdminSession,
        Customer,
        CustomerSession,
        AuditLog,
        Product,
        ProductPlan,
        Capability,
        PlanCapability,
        ProductOffer,
        CommerceOrder,
        CommerceOrderItem,
        CommercePayment,
    ):
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
            if isinstance(column.type, ENUM):
                column.type = column.type.as_generic()
    metadata.create_all(engine)
    return Session(engine)


OWNER = AdminUser(
    id=6001,
    username="cust-commerce-owner",
    password_hash="fake",
    role=AdminRole.OWNER,
    is_active=True,
)


_uid = [8200000000]
_slug = [0]
_req = [0]


def seed_customer(db: Session, *, is_active: bool = True) -> Customer:
    _uid[0] += 1
    customer = Customer(
        telegram_user_id=_uid[0],
        telegram_username=f"user_{_uid[0]}",
        is_active=is_active,
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def seed_catalog(db: Session):
    _slug[0] += 1
    slug = f"cust-widget-{_slug[0]}"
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


def seed_owned_pair(db: Session, customer: Customer):
    _req[0] += 1
    product, plan, offer = seed_catalog(db)
    order, _ = order_service.create_order(
        db=db,
        owner=OWNER,
        customer_id=customer.id,
        request_id=f"cust-ord-{_req[0]}",
        items=[
            {
                "product_id": product.id,
                "plan_id": plan.id,
                "offer_id": offer.id,
                "quantity": 1,
                "unit_amount": 60000,
            }
        ],
    )
    order, _ = order_service.submit_order(db=db, owner=OWNER, order=order)
    _req[0] += 1
    payment, _ = payment_service.prepare_payment(
        db=db, owner=OWNER, order=order, request_id=f"cust-pay-{_req[0]}"
    )
    return order, payment


def make_client(db: Session) -> TestClient:
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app, raise_server_exceptions=False)


def teardown() -> None:
    app.dependency_overrides.clear()


def customer_headers(token: str) -> dict[str, str]:
    return {"Cookie": f"viralinmas_customer_session={token}"}


ORDER_KEYS = {
    "order_reference",
    "status",
    "currency",
    "subtotal_amount",
    "total_amount",
    "submitted_at",
    "cancelled_at",
    "created_at",
    "updated_at",
    "items",
}
ORDER_ITEM_KEYS = {
    "product_slug",
    "plan_slug",
    "offer_slug",
    "product_name",
    "plan_name",
    "offer_name",
    "offer_type",
    "duration_days",
    "quantity",
    "unit_amount",
    "line_total",
}
PAYMENT_KEYS = {
    "payment_reference",
    "order_reference",
    "provider_code",
    "amount",
    "currency",
    "status",
    "expires_at",
    "paid_at",
    "cancelled_at",
    "created_at",
    "updated_at",
}


def test_list_orders_is_owned_and_deterministic() -> None:
    with make_session() as db:
        customer_a = seed_customer(db)
        customer_b = seed_customer(db)
        order_a, _ = seed_owned_pair(db, customer_a)
        order_b, _ = seed_owned_pair(db, customer_b)
        _, token_a, _ = create_customer_session(db, customer_a)
        client = make_client(db)
        try:
            response = client.get(
                "/api/v1/customer/orders", headers=customer_headers(token_a)
            )
            assert response.status_code == 200
            refs = [row["order_reference"] for row in response.json()["data"]]
            assert order_a.order_reference in refs
            assert order_b.order_reference not in refs
            assert set(response.json()["data"][0].keys()) == ORDER_KEYS
            assert "request_id" not in response.json()["data"][0]
            assert "customer_id" not in response.json()["data"][0]
            assert "id" not in response.json()["data"][0]
        finally:
            teardown()


def test_order_detail_owned_200_cross_customer_404() -> None:
    with make_session() as db:
        customer_a = seed_customer(db)
        customer_b = seed_customer(db)
        order_a, _ = seed_owned_pair(db, customer_a)
        order_b, _ = seed_owned_pair(db, customer_b)
        _, token_a, _ = create_customer_session(db, customer_a)
        client = make_client(db)
        try:
            owned = client.get(
                f"/api/v1/customer/orders/{order_a.order_reference}",
                headers=customer_headers(token_a),
            )
            assert owned.status_code == 200
            assert owned.json()["data"]["order_reference"] == order_a.order_reference
            assert set(owned.json()["data"].keys()) == ORDER_KEYS
            assert set(owned.json()["data"]["items"][0].keys()) == ORDER_ITEM_KEYS

            foreign = client.get(
                f"/api/v1/customer/orders/{order_b.order_reference}",
                headers=customer_headers(token_a),
            )
            assert foreign.status_code == 404
            assert foreign.json()["data"]["order_reference"] != order_b.order_reference if "data" in foreign.json() and isinstance(foreign.json().get("data"), dict) else True
        finally:
            teardown()


def test_order_list_status_filter_stays_owned() -> None:
    with make_session() as db:
        customer_a = seed_customer(db)
        customer_b = seed_customer(db)
        order_a, _ = seed_owned_pair(db, customer_a)
        _, _ = seed_owned_pair(db, customer_b)
        _, token_a, _ = create_customer_session(db, customer_a)
        client = make_client(db)
        try:
            response = client.get(
                "/api/v1/customer/orders?status=AWAITING_PAYMENT",
                headers=customer_headers(token_a),
            )
            assert response.status_code == 200
            refs = [row["order_reference"] for row in response.json()["data"]]
            assert refs == [order_a.order_reference]
        finally:
            teardown()


def test_list_payments_is_owned() -> None:
    with make_session() as db:
        customer_a = seed_customer(db)
        customer_b = seed_customer(db)
        _, payment_a = seed_owned_pair(db, customer_a)
        _, payment_b = seed_owned_pair(db, customer_b)
        _, token_a, _ = create_customer_session(db, customer_a)
        client = make_client(db)
        try:
            response = client.get(
                "/api/v1/customer/payments", headers=customer_headers(token_a)
            )
            assert response.status_code == 200
            refs = [row["payment_reference"] for row in response.json()["data"]]
            assert payment_a.payment_reference in refs
            assert payment_b.payment_reference not in refs
            assert set(response.json()["data"][0].keys()) == PAYMENT_KEYS
            assert "request_id" not in response.json()["data"][0]
            assert "provider_payment_id" not in response.json()["data"][0]
            assert "id" not in response.json()["data"][0]
            assert "order_id" not in response.json()["data"][0]
        finally:
            teardown()


def test_payment_detail_owned_200_cross_customer_404() -> None:
    with make_session() as db:
        customer_a = seed_customer(db)
        customer_b = seed_customer(db)
        _, payment_a = seed_owned_pair(db, customer_a)
        _, payment_b = seed_owned_pair(db, customer_b)
        _, token_a, _ = create_customer_session(db, customer_a)
        client = make_client(db)
        try:
            owned = client.get(
                f"/api/v1/customer/payments/{payment_a.payment_reference}",
                headers=customer_headers(token_a),
            )
            assert owned.status_code == 200
            assert owned.json()["data"]["payment_reference"] == payment_a.payment_reference
            assert set(owned.json()["data"].keys()) == PAYMENT_KEYS

            foreign = client.get(
                f"/api/v1/customer/payments/{payment_b.payment_reference}",
                headers=customer_headers(token_a),
            )
            assert foreign.status_code == 404
        finally:
            teardown()


def test_payment_list_filters_stay_owned() -> None:
    with make_session() as db:
        customer_a = seed_customer(db)
        customer_b = seed_customer(db)
        order_a, payment_a = seed_owned_pair(db, customer_a)
        _, _ = seed_owned_pair(db, customer_b)
        _, token_a, _ = create_customer_session(db, customer_a)
        client = make_client(db)
        try:
            by_status = client.get(
                "/api/v1/customer/payments?status=INITIATED",
                headers=customer_headers(token_a),
            )
            assert by_status.status_code == 200
            assert [row["payment_reference"] for row in by_status.json()["data"]] == [
                payment_a.payment_reference
            ]

            by_order = client.get(
                f"/api/v1/customer/payments?order_reference={order_a.order_reference}",
                headers=customer_headers(token_a),
            )
            assert by_order.status_code == 200
            assert [row["payment_reference"] for row in by_order.json()["data"]] == [
                payment_a.payment_reference
            ]
        finally:
            teardown()


def test_customer_id_selector_cannot_cross_ownership() -> None:
    with make_session() as db:
        customer_a = seed_customer(db)
        customer_b = seed_customer(db)
        order_a, _ = seed_owned_pair(db, customer_a)
        order_b, _ = seed_owned_pair(db, customer_b)
        _, payment_a = seed_owned_pair(db, customer_a)
        _, payment_b = seed_owned_pair(db, customer_b)
        del payment_b
        _, token_a, _ = create_customer_session(db, customer_a)
        client = make_client(db)
        try:
            orders = client.get(
                f"/api/v1/customer/orders?customer_id={customer_b.id}",
                headers=customer_headers(token_a),
            )
            assert orders.status_code == 200
            refs = [row["order_reference"] for row in orders.json()["data"]]
            assert order_a.order_reference in refs
            assert order_b.order_reference not in refs

            payments = client.get(
                f"/api/v1/customer/payments?customer_id={customer_b.id}",
                headers=customer_headers(token_a),
            )
            assert payments.status_code == 200
            refs = [row["payment_reference"] for row in payments.json()["data"]]
            assert payment_a.payment_reference in refs
        finally:
            teardown()


def test_no_cookie_is_unauthorized() -> None:
    with make_session() as db:
        customer_a = seed_customer(db)
        order_a, payment_a = seed_owned_pair(db, customer_a)
        client = make_client(db)
        try:
            assert client.get("/api/v1/customer/orders").status_code == 401
            assert (
                client.get(
                    f"/api/v1/customer/orders/{order_a.order_reference}"
                ).status_code
                == 401
            )
            assert client.get("/api/v1/customer/payments").status_code == 401
            assert (
                client.get(
                    f"/api/v1/customer/payments/{payment_a.payment_reference}"
                ).status_code
                == 401
            )
        finally:
            teardown()


def test_admin_cookie_does_not_authenticate_customer_routes() -> None:
    with make_session() as db:
        customer_a = seed_customer(db)
        order_a, payment_a = seed_owned_pair(db, customer_a)
        admin_token = "customer-commerce-admin-boundary"
        owner = AdminUser(
            id=OWNER.id,
            username=OWNER.username,
            password_hash=OWNER.password_hash,
            role=OWNER.role,
            is_active=True,
        )
        db.add(owner)
        db.add(
            AdminSession(
                admin_user_id=OWNER.id,
                token_hash=hash_session_token(admin_token),
                expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            )
        )
        db.commit()
        client = make_client(db)
        try:
            admin_cookie = {"Cookie": f"viralinmas_session={admin_token}"}
            assert (
                client.get("/api/v1/customer/orders", headers=admin_cookie).status_code
                == 401
            )
            assert (
                client.get(
                    f"/api/v1/customer/orders/{order_a.order_reference}",
                    headers=admin_cookie,
                ).status_code
                == 401
            )
            assert (
                client.get(
                    "/api/v1/customer/payments", headers=admin_cookie
                ).status_code
                == 401
            )
            assert (
                client.get(
                    f"/api/v1/customer/payments/{payment_a.payment_reference}",
                    headers=admin_cookie,
                ).status_code
                == 401
            )
        finally:
            teardown()


def test_customer_cookie_does_not_authenticate_admin_routes() -> None:
    with make_session() as db:
        customer_a = seed_customer(db)
        order_a, _ = seed_owned_pair(db, customer_a)
        _, token_a, _ = create_customer_session(db, customer_a)
        client = make_client(db)
        try:
            headers = customer_headers(token_a)
            assert (
                client.get("/api/v1/commerce/orders", headers=headers).status_code
                == 401
            )
            assert (
                client.get(
                    f"/api/v1/commerce/orders/{order_a.id}", headers=headers
                ).status_code
                == 401
            )
            assert (
                client.get("/api/v1/commerce/payments", headers=headers).status_code
                == 401
            )
        finally:
            teardown()


def test_inactive_customer_rejected() -> None:
    with make_session() as db:
        customer_a = seed_customer(db)
        _, token_a, _ = create_customer_session(db, customer_a)
        customer_a.is_active = False
        db.commit()
        client = make_client(db)
        try:
            assert (
                client.get(
                    "/api/v1/customer/orders", headers=customer_headers(token_a)
                ).status_code
                == 401
            )
            assert (
                client.get(
                    "/api/v1/customer/payments", headers=customer_headers(token_a)
                ).status_code
                == 401
            )
        finally:
            teardown()


def test_expired_and_revoked_sessions_rejected() -> None:
    with make_session() as db:
        customer_a = seed_customer(db)
        order_a, _ = seed_owned_pair(db, customer_a)
        db.add(
            CustomerSession(
                customer_id=customer_a.id,
                token_hash=hash_session_token("customer-commerce-expired"),
                expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
            )
        )
        db.add(
            CustomerSession(
                customer_id=customer_a.id,
                token_hash=hash_session_token("customer-commerce-revoked"),
                expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
                revoked_at=datetime.now(timezone.utc),
            )
        )
        db.commit()
        client = make_client(db)
        try:
            expired = {"Cookie": "viralinmas_customer_session=customer-commerce-expired"}
            revoked = {"Cookie": "viralinmas_customer_session=customer-commerce-revoked"}
            assert client.get("/api/v1/customer/orders", headers=expired).status_code == 401
            assert client.get("/api/v1/customer/orders", headers=revoked).status_code == 401
            assert (
                client.get(
                    f"/api/v1/customer/orders/{order_a.order_reference}",
                    headers=expired,
                ).status_code
                == 401
            )
        finally:
            teardown()


def test_service_ownership_predicates_are_sql_level() -> None:
    with make_session() as db:
        customer_a = seed_customer(db)
        customer_b = seed_customer(db)
        order_a, payment_a = seed_owned_pair(db, customer_a)
        order_b, payment_b = seed_owned_pair(db, customer_b)

        assert [
            order.order_reference
            for order in order_service.list_customer_orders(
                db, customer_id=customer_a.id
            )
        ] == [order_a.order_reference]
        assert (
            order_service.get_customer_order_by_reference(
                db,
                customer_id=customer_a.id,
                order_reference=order_b.order_reference,
            )
            is None
        )
        assert (
            order_service.get_customer_order_by_reference(
                db,
                customer_id=customer_a.id,
                order_reference=order_a.order_reference,
            ).id
            == order_a.id
        )

        assert [
            payment.payment_reference
            for payment in payment_service.list_customer_payments(
                db, customer_id=customer_a.id
            )
        ] == [payment_a.payment_reference]
        assert (
            payment_service.get_customer_payment_by_reference(
                db,
                customer_id=customer_a.id,
                payment_reference=payment_b.payment_reference,
            )
            is None
        )
        assert (
            payment_service.get_customer_payment_by_reference(
                db,
                customer_id=customer_a.id,
                payment_reference=payment_a.payment_reference,
            ).id
            == payment_a.id
        )
        assert order_b.customer_id == customer_b.id
        assert payment_b.order_id == order_b.id


def test_admin_api_behavior_unchanged() -> None:
    with make_session() as db:
        from app.auth.session import get_current_admin

        customer_a = seed_customer(db)
        customer_b = seed_customer(db)
        order_a, payment_a = seed_owned_pair(db, customer_a)
        _, _ = seed_owned_pair(db, customer_b)

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_admin] = lambda: OWNER
        client = TestClient(app, raise_server_exceptions=False)
        try:
            listed = client.get("/api/v1/commerce/orders")
            assert listed.status_code == 200
            assert len(listed.json()["data"]) == 2
            detail = client.get(f"/api/v1/commerce/orders/{order_a.id}")
            assert detail.status_code == 200
            payments = client.get("/api/v1/commerce/payments")
            assert payments.status_code == 200
            assert len(payments.json()["data"]) == 2
            payment_detail = client.get(
                f"/api/v1/commerce/payments/{payment_a.payment_reference}"
            )
            assert payment_detail.status_code == 200
        finally:
            teardown()


def test_customer_routes_expose_no_mutation_surface() -> None:
    with make_session() as db:
        customer_a = seed_customer(db)
        order_a, payment_a = seed_owned_pair(db, customer_a)
        _, token_a, _ = create_customer_session(db, customer_a)
        client = make_client(db)
        try:
            headers = customer_headers(token_a)
            assert (
                client.post("/api/v1/customer/orders", json={}, headers=headers).status_code
                in (404, 405)
            )
            assert (
                client.post(
                    f"/api/v1/customer/orders/{order_a.order_reference}/submit",
                    headers=headers,
                ).status_code
                in (404, 405)
            )
            assert (
                client.post(
                    f"/api/v1/customer/orders/{order_a.order_reference}/cancel",
                    headers=headers,
                ).status_code
                in (404, 405)
            )
            assert (
                client.post(
                    "/api/v1/customer/payments", json={}, headers=headers
                ).status_code
                in (404, 405)
            )
            assert (
                client.post(
                    f"/api/v1/customer/payments/{payment_a.payment_reference}/paid",
                    headers=headers,
                ).status_code
                in (404, 405)
            )
            # Numeric admin-style identifiers must not resolve owned references.
            assert (
                client.get(
                    f"/api/v1/customer/orders/{order_a.id}", headers=headers
                ).status_code
                == 404
            )
        finally:
            teardown()
