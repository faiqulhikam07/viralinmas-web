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

from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminRole,
    AdminUser,
    AuditLog,
    Capability,
    CommerceOrder,
    CommerceOrderItem,
    CommerceOrderStatus,
    CommercePayment,
    CommercePaymentStatus,
    Customer,
    PlanCapability,
    Product,
    ProductOffer,
    ProductPlan,
)
from app.services import commerce_order_service as order_service
from app.services import commerce_payment_service as payment_service
from app.services.commerce_payment_providers import (
    PaymentProviderRequest,
    ProviderPaymentResult,
    get_payment_provider,
    register_payment_provider,
)


class FakePaymentProvider:
    provider_code = "FAKE"

    def __init__(self) -> None:
        self.calls: list[PaymentProviderRequest] = []

    def request_payment(
        self, request: PaymentProviderRequest
    ) -> ProviderPaymentResult:
        self.calls.append(request)
        return ProviderPaymentResult(
            provider_payment_id=f"FAKE-{request.payment_reference}",
            status="PENDING",
            expires_at=request.expires_at,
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
        AuditLog,
        Customer,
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
    id=5001,
    username="pay-owner",
    password_hash="fake",
    role=AdminRole.OWNER,
    is_active=True,
)
ADMIN = AdminUser(
    id=5002,
    username="pay-admin",
    password_hash="fake",
    role=AdminRole.ADMIN,
    is_active=True,
)


def ensure_fake_provider() -> FakePaymentProvider:
    existing = get_payment_provider("FAKE")
    if existing is not None:
        assert isinstance(existing, FakePaymentProvider)
        return existing
    fake = FakePaymentProvider()
    register_payment_provider(fake)
    return fake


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


_uid = [7000000000]


def seed_customer(db: Session) -> Customer:
    _uid[0] += 1
    customer = Customer(telegram_user_id=_uid[0])
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


_slug = [0]


def seed_catalog(db: Session):
    _slug[0] += 1
    slug = f"pay-widget-{_slug[0]}"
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


_req = [0]


def submitted_order(db: Session, *, unit_amount: int = 75000):
    customer = seed_customer(db)
    product, plan, offer = seed_catalog(db)
    _req[0] += 1
    order, _ = order_service.create_order(
        db=db,
        owner=OWNER,
        customer_id=customer.id,
        request_id=f"pay-ord-{_req[0]}",
        items=[
            {
                "product_id": product.id,
                "plan_id": plan.id,
                "offer_id": offer.id,
                "quantity": 2,
                "unit_amount": unit_amount,
            }
        ],
    )
    order, _ = order_service.submit_order(db=db, owner=OWNER, order=order)
    assert order.status == CommerceOrderStatus.AWAITING_PAYMENT
    return order


def payment_count(db: Session) -> int:
    return db.query(CommercePayment).count()


def prepare_audits(db: Session) -> int:
    return (
        db.query(AuditLog)
        .filter(AuditLog.action == "commerce.payment.prepare")
        .count()
    )


# ── Domain: server-side copy, INITIATED default ───────────────────────


def test_prepare_copies_amount_currency_and_stays_initiated() -> None:
    with make_session() as db:
        order = submitted_order(db)
        payment, replayed = payment_service.prepare_payment(
            db=db, owner=OWNER, order=order, request_id="pay-req-001"
        )
        assert replayed is False
        assert payment.payment_reference.startswith("PAY-")
        assert payment.order_id == order.id
        # Server-side copy: 2 x 75000, currency from order.
        assert payment.amount == 150000
        assert payment.currency == "IDR"
        assert payment.status == CommercePaymentStatus.INITIATED
        assert payment.provider_payment_id is None
        assert prepare_audits(db) == 1


def test_status_enum_contract() -> None:
    assert {member.value for member in CommercePaymentStatus} == {
        "INITIATED",
        "PENDING",
        "PAID",
        "FAILED",
        "CANCELLED",
        "EXPIRED",
    }


def test_commerce_payment_fk_only_commerce_order() -> None:
    fk_tables = {
        fk.column.table.name
        for fk in CommercePayment.__table__.foreign_keys
    }
    assert fk_tables == {"commerce_orders"}
    assert "users" not in fk_tables
    assert "transactions" not in fk_tables


# ── Idempotency ──────────────────────────────────────────────────────


def test_exact_replay_returns_same_payment_without_new_audit() -> None:
    with make_session() as db:
        order = submitted_order(db)
        first, replayed = payment_service.prepare_payment(
            db=db, owner=OWNER, order=order, request_id="pay-req-replay"
        )
        assert replayed is False

        second, replayed = payment_service.prepare_payment(
            db=db, owner=OWNER, order=order, request_id="pay-req-replay"
        )
        assert replayed is True
        assert second.id == first.id
        assert second.payment_reference == first.payment_reference
        assert payment_count(db) == 1
        assert prepare_audits(db) == 1


def test_request_id_reused_for_other_order_is_conflict() -> None:
    with make_session() as db:
        first_order = submitted_order(db)
        second_order = submitted_order(db)
        payment_service.prepare_payment(
            db=db, owner=OWNER, order=first_order, request_id="pay-req-shared"
        )
        try:
            payment_service.prepare_payment(
                db=db, owner=OWNER, order=second_order, request_id="pay-req-shared"
            )
        except payment_service.PaymentConflictError:
            pass
        else:
            raise AssertionError("expected PaymentConflictError")
        assert payment_count(db) == 1


def test_max_one_active_payment_per_order() -> None:
    with make_session() as db:
        order = submitted_order(db)
        payment_service.prepare_payment(
            db=db, owner=OWNER, order=order, request_id="pay-req-active-1"
        )
        try:
            payment_service.prepare_payment(
                db=db, owner=OWNER, order=order, request_id="pay-req-active-2"
            )
        except payment_service.PaymentConflictError:
            pass
        else:
            raise AssertionError("expected PaymentConflictError")
        assert payment_count(db) == 1
        assert prepare_audits(db) == 1


# ── State gate: only AWAITING_PAYMENT ────────────────────────────────


def test_prepare_rejected_unless_awaiting_payment() -> None:
    with make_session() as db:
        customer = seed_customer(db)
        product, plan, offer = seed_catalog(db)
        order, _ = order_service.create_order(
            db=db,
            owner=OWNER,
            customer_id=customer.id,
            request_id="pay-ord-draft",
            items=[
                {
                    "product_id": product.id,
                    "plan_id": plan.id,
                    "offer_id": offer.id,
                    "quantity": 1,
                    "unit_amount": 50000,
                }
            ],
        )
        assert order.status == CommerceOrderStatus.DRAFT
        try:
            payment_service.prepare_payment(
                db=db, owner=OWNER, order=order, request_id="pay-req-draft"
            )
        except payment_service.PaymentConflictError:
            pass
        else:
            raise AssertionError("expected PaymentConflictError for DRAFT")

        order, _ = order_service.cancel_order(db=db, owner=OWNER, order=order)
        try:
            payment_service.prepare_payment(
                db=db, owner=OWNER, order=order, request_id="pay-req-cancelled"
            )
        except payment_service.PaymentConflictError:
            pass
        else:
            raise AssertionError("expected PaymentConflictError for CANCELLED")
        assert payment_count(db) == 0


# ── Provider-neutral attach ──────────────────────────────────────────


def test_fake_provider_attach_moves_initiated_to_pending() -> None:
    fake = ensure_fake_provider()
    with make_session() as db:
        order = submitted_order(db)
        payment, replayed = payment_service.prepare_payment(
            db=db,
            owner=OWNER,
            order=order,
            request_id="pay-req-fake",
            provider_code="FAKE",
        )
        assert replayed is False
        assert payment.status == CommercePaymentStatus.PENDING
        assert payment.provider_code == "FAKE"
        assert payment.provider_payment_id == f"FAKE-{payment.payment_reference}"
        # Neutral DTO crossed the boundary exactly once.
        assert fake.calls, "FakePaymentProvider was not called"
        last = fake.calls[-1]
        assert last.order_reference == order.order_reference
        assert last.amount == order.total_amount
        assert last.currency == "IDR"
        # Amount still server-side, never from provider/client.
        assert payment.amount == order.total_amount


def test_unknown_provider_conflicts_and_persists_nothing() -> None:
    with make_session() as db:
        order = submitted_order(db)
        try:
            payment_service.prepare_payment(
                db=db,
                owner=OWNER,
                order=order,
                request_id="pay-req-unknown",
                provider_code="NOT-A-PROVIDER",
            )
        except payment_service.PaymentConflictError:
            pass
        else:
            raise AssertionError("expected PaymentConflictError")
        assert payment_count(db) == 0
        assert prepare_audits(db) == 0


def test_duplicate_provider_registration_fails_closed() -> None:
    ensure_fake_provider()
    try:
        register_payment_provider(FakePaymentProvider())
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError on duplicate provider")


# ── No PAID path in P05 ──────────────────────────────────────────────


def test_no_manual_mark_paid_path_exists() -> None:
    for name in (
        "mark_paid",
        "mark_as_paid",
        "set_paid",
        "complete_payment",
        "fulfill_payment",
        "capture_payment",
    ):
        assert not hasattr(payment_service, name), name


def test_prepare_paths_never_yield_paid() -> None:
    ensure_fake_provider()
    with make_session() as db:
        plain = submitted_order(db)
        payment, _ = payment_service.prepare_payment(
            db=db, owner=OWNER, order=plain, request_id="pay-req-nopaid-1"
        )
        assert payment.status != CommercePaymentStatus.PAID
        assert payment.paid_at is None

        attached_order = submitted_order(db)
        attached, _ = payment_service.prepare_payment(
            db=db,
            owner=OWNER,
            order=attached_order,
            request_id="pay-req-nopaid-2",
            provider_code="FAKE",
        )
        assert attached.status == CommercePaymentStatus.PENDING
        assert attached.paid_at is None


# ── Read-only API: RBAC / filters / response safety ──────────────────


def test_admin_read_anonymous_401() -> None:
    with make_session() as db:
        order = submitted_order(db)
        payment, _ = payment_service.prepare_payment(
            db=db, owner=OWNER, order=order, request_id="pay-req-api"
        )
        ref = payment.payment_reference

        admin_client = make_client(db, as_user=ADMIN)
        try:
            assert admin_client.get("/api/v1/commerce/payments").status_code == 200
            detail = admin_client.get(f"/api/v1/commerce/payments/{ref}")
            assert detail.status_code == 200
            assert detail.json()["data"]["payment_reference"] == ref
            assert admin_client.get("/api/v1/commerce/payments/NOPE").status_code == 404
        finally:
            teardown()

        anon_client = make_anonymous_client(db)
        try:
            assert anon_client.get("/api/v1/commerce/payments").status_code == 401
            assert anon_client.get(f"/api/v1/commerce/payments/{ref}").status_code == 401
        finally:
            teardown()


def test_no_mutation_payment_api() -> None:
    with make_session() as db:
        order = submitted_order(db)
        payment, _ = payment_service.prepare_payment(
            db=db, owner=OWNER, order=order, request_id="pay-req-nomut"
        )
        ref = payment.payment_reference
        client = make_client(db)
        try:
            for method, path in (
                ("post", "/api/v1/commerce/payments"),
                ("put", "/api/v1/commerce/payments"),
                ("patch", "/api/v1/commerce/payments"),
                ("delete", "/api/v1/commerce/payments"),
                ("post", f"/api/v1/commerce/payments/{ref}"),
                ("put", f"/api/v1/commerce/payments/{ref}"),
                ("patch", f"/api/v1/commerce/payments/{ref}"),
                ("delete", f"/api/v1/commerce/payments/{ref}"),
            ):
                if method == "delete":
                    response = getattr(client, method)(path)
                else:
                    response = getattr(client, method)(path, json={})
                assert response.status_code in (404, 405), (method, path)
            for path in (
                f"/api/v1/commerce/payments/{ref}/paid",
                f"/api/v1/commerce/payments/{ref}/complete",
                f"/api/v1/commerce/payments/{ref}/capture",
                f"/api/v1/commerce/payments/{ref}/webhook",
                f"/api/v1/commerce/payments/{ref}/status",
            ):
                assert client.post(path).status_code in (404, 405), path
        finally:
            teardown()


def test_no_manual_mark_paid_via_order_api_either() -> None:
    with make_session() as db:
        order = submitted_order(db)
        client = make_client(db)
        try:
            for path in ("paid", "complete", "fulfill", "capture", "payment"):
                response = client.post(f"/api/v1/commerce/orders/{order.id}/{path}")
                assert response.status_code in (404, 405), path
        finally:
            teardown()


def test_list_filters_and_response_safety() -> None:
    ensure_fake_provider()
    with make_session() as db:
        first = submitted_order(db)
        second = submitted_order(db)
        payment_service.prepare_payment(
            db=db, owner=OWNER, order=first, request_id="pay-req-f1"
        )
        payment_service.prepare_payment(
            db=db,
            owner=OWNER,
            order=second,
            request_id="pay-req-f2",
            provider_code="FAKE",
        )
        client = make_client(db)
        try:
            all_payments = client.get("/api/v1/commerce/payments")
            assert len(all_payments.json()["data"]) == 2

            filtered = client.get(f"/api/v1/commerce/payments?order_id={first.id}")
            assert len(filtered.json()["data"]) == 1
            assert filtered.json()["data"][0]["order_id"] == first.id

            by_status = client.get("/api/v1/commerce/payments?status=PENDING")
            assert len(by_status.json()["data"]) == 1
            assert by_status.json()["data"][0]["status"] == "PENDING"

            payload = filtered.json()["data"][0]
            assert set(payload.keys()) == {
                "id", "payment_reference", "order_id", "order_reference",
                "provider_code", "provider_payment_id", "amount", "currency",
                "status", "expires_at", "paid_at", "cancelled_at",
                "created_at", "updated_at",
            }
            # No secret/request internals leak to the API surface.
            assert "request_id" not in payload
        finally:
            teardown()
