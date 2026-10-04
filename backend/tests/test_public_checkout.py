import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

from datetime import datetime, timezone

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import JSON, MetaData, create_engine, func, select
from sqlalchemy.dialects.postgresql import ENUM, JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.v1.public_checkout import get_checkout_provider
from app.core.config import settings
from app.auth.session import hash_session_token
from app.db.session import get_db
from app.main import app
from app.models import (
    AuditLog,
    AdminUser,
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
    ProductPlan,
    RentalEntitlement,
)
from app.services.commerce_payment_providers import (
    PaymentProviderRequest,
    ProviderPaymentResult,
)
from app.services.commerce_payment_webhook_service import (
    ProviderWebhookEvent,
    process_provider_webhook,
)
from app.services.doku_checkout_sandbox_adapter import DOKU_PROVIDER_CODE


class FakeDOKUProvider:
    provider_code = DOKU_PROVIDER_CODE

    def __init__(
        self,
        checkout_url: str = "https://sandbox.doku.com/checkout-link-v2/test-safe-token",
        *,
        missing_provider_id: bool = False,
    ):
        self.checkout_url = checkout_url
        self.missing_provider_id = missing_provider_id
        self.requests: list[PaymentProviderRequest] = []

    def request_payment(self, request: PaymentProviderRequest) -> ProviderPaymentResult:
        self.requests.append(request)
        return ProviderPaymentResult(
            provider_payment_id=(
                None if self.missing_provider_id else request.payment_reference
            ),
            status="PENDING",
            checkout_url=self.checkout_url,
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
    ):
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
            if isinstance(column.type, ENUM):
                column.type = column.type.as_generic()
    metadata.create_all(engine)
    return Session(engine)


def seed(db: Session, *, price: int | None = 125_000):
    customer = Customer(
        telegram_user_id=99112233,
        telegram_username="checkout_customer",
        is_active=True,
    )
    product = Product(slug="checkout-product", name="Checkout Product", is_active=True)
    db.add_all([customer, product])
    db.flush()
    plan = ProductPlan(
        product_id=product.id,
        code="PRO",
        slug="pro",
        name="Pro",
        is_active=True,
    )
    db.add(plan)
    db.flush()
    offer = ProductOffer(
        plan_id=plan.id,
        slug="checkout-rental-30",
        name="Rental 30 Hari",
        offer_type="rental",
        duration_days=30,
        price=price,
        is_active=True,
    )
    db.add(offer)
    token = "public-checkout-customer-session"
    db.flush()
    db.add(
        CustomerSession(
            customer_id=customer.id,
            token_hash=hash_session_token(token),
            expires_at=datetime(2030, 1, 1, tzinfo=timezone.utc),
        )
    )
    db.commit()
    return customer, product, plan, offer, token


def client_for(db: Session, provider: FakeDOKUProvider) -> TestClient:
    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_checkout_provider] = lambda: provider
    return TestClient(app, raise_server_exceptions=False)


def auth(token: str) -> dict[str, str]:
    return {"Cookie": f"viralinmas_customer_session={token}"}


def payload(**overrides):
    value = {
        "product_slug": "checkout-product",
        "offer_slug": "checkout-rental-30",
        "request_id": "d18828a6-6274-4a50-9f80-b75a94959130",
    }
    value.update(overrides)
    return value


def test_provider_resolver_is_server_gated_and_allowlisted(monkeypatch) -> None:
    from app.services.commerce_payment_providers import (
        PaymentProvider,
        ProviderPaymentResult,
        get_payment_provider,
        register_payment_provider,
    )
    from app.services.doku_checkout_sandbox_adapter import (
        DOKUCheckoutSandboxAdapter,
        HttpxDOKUTransport,
    )

    monkeypatch.setattr(settings, "commerce_payment_gateway_enabled", False)
    with pytest.raises(HTTPException) as disabled:
        get_checkout_provider()
    assert disabled.value.status_code == 503

    monkeypatch.setattr(settings, "commerce_payment_gateway_enabled", True)
    monkeypatch.setattr(settings, "commerce_payment_gateway_sandbox_mode", True)
    monkeypatch.setattr(settings, "commerce_payment_gateway_provider", "EVIL")
    with pytest.raises(HTTPException) as untrusted:
        get_checkout_provider()
    assert untrusted.value.status_code == 503

    monkeypatch.setattr(settings, "commerce_payment_gateway_provider", DOKU_PROVIDER_CODE)
    monkeypatch.setattr(settings, "doku_sandbox_enabled", True)
    monkeypatch.setattr(settings, "doku_sandbox_mode", True)
    monkeypatch.setattr(settings, "doku_client_id", "dummy-client")
    monkeypatch.setattr(settings, "doku_secret_key", SecretStr("dummy-secret"))

    if get_payment_provider(DOKU_PROVIDER_CODE) is None:
        class DOKUProvider(PaymentProvider):
            provider_code = DOKU_PROVIDER_CODE

            def request_payment(self, request: PaymentProviderRequest) -> ProviderPaymentResult:
                adapter = DOKUCheckoutSandboxAdapter.from_settings(settings, HttpxDOKUTransport())
                return adapter.request_payment(request)

        register_payment_provider(DOKUProvider())
    try:
        assert get_checkout_provider().provider_code == DOKU_PROVIDER_CODE
    finally:
        from app.services.commerce_payment_providers import _registry
        if DOKU_PROVIDER_CODE in _registry:
            del _registry[DOKU_PROVIDER_CODE]


@pytest.fixture(autouse=True)
def clear_overrides():
    yield
    app.dependency_overrides.clear()


def test_valid_checkout_is_server_priced_snapshotted_and_safe() -> None:
    with make_session() as db:
        _, _, _, offer, token = seed(db)
        provider = FakeDOKUProvider()
        response = client_for(db, provider).post(
            "/api/v1/checkout", json=payload(), headers=auth(token)
        )

        assert response.status_code == 201
        data = response.json()["data"]
        assert data["total_amount"] == offer.price == 125_000
        assert data["order_status"] == "AWAITING_PAYMENT"
        assert data["payment_status"] == "PENDING"
        assert data["provider_code"] == DOKU_PROVIDER_CODE
        assert data["checkout_url"].startswith("https://sandbox.doku.com/")
        assert data["item"] == {
            "product_slug": "checkout-product",
            "plan_slug": "pro",
            "offer_slug": "checkout-rental-30",
            "product_name": "Checkout Product",
            "plan_name": "Pro",
            "offer_name": "Rental 30 Hari",
            "offer_type": "rental",
            "duration_days": 30,
            "quantity": 1,
            "unit_amount": 125_000,
            "line_total": 125_000,
        }
        assert provider.requests[0].amount == 125_000
        assert "provider_payment_id" not in data
        assert "request_id" not in data
        assert "secret" not in str(response.json()).lower()


def test_price_and_provider_tampering_are_rejected() -> None:
    with make_session() as db:
        _, _, _, _, token = seed(db)
        client = client_for(db, FakeDOKUProvider())
        for injected in (
            {"price": 1},
            {"unit_amount": 1},
            {"provider": "EVIL"},
            {"duration_days": 3650},
        ):
            response = client.post(
                "/api/v1/checkout",
                json=payload(**injected),
                headers=auth(token),
            )
            assert response.status_code == 422
        assert db.scalar(select(func.count()).select_from(CommerceOrder)) == 0


@pytest.mark.parametrize("target", ["product", "plan", "offer"])
def test_inactive_catalog_hierarchy_is_rejected(target: str) -> None:
    with make_session() as db:
        _, product, plan, offer, token = seed(db)
        entity = {"product": product, "plan": plan, "offer": offer}[target]
        entity.is_active = False
        db.commit()
        response = client_for(db, FakeDOKUProvider()).post(
            "/api/v1/checkout", json=payload(), headers=auth(token)
        )
        assert response.status_code == 404
        assert db.scalar(select(func.count()).select_from(CommerceOrder)) == 0


def test_missing_invalid_offer_and_missing_price_fail_closed() -> None:
    with make_session() as db:
        _, _, _, _, token = seed(db, price=None)
        client = client_for(db, FakeDOKUProvider())
        missing_price = client.post("/api/v1/checkout", json=payload(), headers=auth(token))
        missing_offer = client.post(
            "/api/v1/checkout",
            json=payload(offer_slug="does-not-exist", request_id="another-safe-request"),
            headers=auth(token),
        )
        assert missing_price.status_code == 409
        assert missing_offer.status_code == 404
        assert db.scalar(select(func.count()).select_from(CommercePayment)) == 0


def test_retry_replays_one_order_one_payment_and_one_provider_create() -> None:
    with make_session() as db:
        _, _, _, _, token = seed(db)
        provider = FakeDOKUProvider()
        client = client_for(db, provider)
        first = client.post("/api/v1/checkout", json=payload(), headers=auth(token))
        second = client.post("/api/v1/checkout", json=payload(), headers=auth(token))
        assert first.status_code == second.status_code == 201
        assert first.json()["data"]["order_reference"] == second.json()["data"]["order_reference"]
        assert second.json()["data"]["replayed"] is True
        assert len(provider.requests) == 1
        assert db.scalar(select(func.count()).select_from(CommerceOrder)) == 1
        assert db.scalar(select(func.count()).select_from(CommercePayment)) == 1


@pytest.mark.parametrize(
    "provider",
    [
        FakeDOKUProvider("https://evil.example/steal"),
        FakeDOKUProvider(missing_provider_id=True),
    ],
)
def test_malformed_provider_result_rolls_back_everything(provider) -> None:
    with make_session() as db:
        _, _, _, _, token = seed(db)
        response = client_for(db, provider).post(
            "/api/v1/checkout", json=payload(), headers=auth(token)
        )
        assert response.status_code == 502
        assert response.json()["detail"] == "Checkout provider tidak tersedia."
        assert db.scalar(select(func.count()).select_from(CommerceOrder)) == 0
        assert db.scalar(select(func.count()).select_from(CommercePayment)) == 0


def test_status_requires_session_is_owner_scoped_and_cannot_forge_paid() -> None:
    with make_session() as db:
        customer, _, _, _, token = seed(db)
        provider = FakeDOKUProvider()
        client = client_for(db, provider)
        created = client.post("/api/v1/checkout", json=payload(), headers=auth(token))
        reference = created.json()["data"]["order_reference"]

        assert client.get(f"/api/v1/checkout/{reference}").status_code == 401
        status_response = client.get(
            f"/api/v1/checkout/{reference}?status=PAID", headers=auth(token)
        )
        assert status_response.status_code == 200
        assert status_response.json()["data"]["payment_status"] == "PENDING"
        assert status_response.json()["data"]["order_status"] == "AWAITING_PAYMENT"

        other = Customer(telegram_user_id=44889911, is_active=True)
        db.add(other)
        db.flush()
        other_token = "other-customer-session"
        db.add(
            CustomerSession(
                customer_id=other.id,
                token_hash=hash_session_token(other_token),
                expires_at=datetime(2030, 1, 1, tzinfo=timezone.utc),
            )
        )
        db.commit()
        assert customer.id != other.id
        assert client.get(
            f"/api/v1/checkout/{reference}", headers=auth(other_token)
        ).status_code == 404


def test_verified_paid_event_synchronizes_order_and_duplicate_is_idempotent() -> None:
    with make_session() as db:
        _, _, _, _, token = seed(db)
        provider = FakeDOKUProvider()
        client = client_for(db, provider)
        created = client.post("/api/v1/checkout", json=payload(), headers=auth(token))
        data = created.json()["data"]
        event = ProviderWebhookEvent(
            provider_code=DOKU_PROVIDER_CODE,
            provider_event_id="checkout-paid-event-1",
            provider_reference=data["payment_reference"],
            status="PAID",
            raw_status="SUCCESS",
            amount=data["total_amount"],
        )
        applied = process_provider_webhook(db, event=event)
        duplicate = process_provider_webhook(db, event=event)
        assert applied.reason.value == "paid-transition-applied"
        assert duplicate.reason.value == "duplicate-event"

        payment = db.scalar(select(CommercePayment))
        order = db.scalar(select(CommerceOrder))
        assert payment.status is CommercePaymentStatus.PAID
        assert order.status is CommerceOrderStatus.PAID

        status_response = client.get(
            f"/api/v1/checkout/{data['order_reference']}", headers=auth(token)
        )
        assert status_response.json()["data"]["payment_status"] == "PAID"
        assert status_response.json()["data"]["order_status"] == "PAID"
        assert status_response.json()["data"]["checkout_url"] is None

        replay = client.post("/api/v1/checkout", json=payload(), headers=auth(token))
        assert replay.status_code == 201
        assert replay.json()["data"]["replayed"] is True
        assert replay.json()["data"]["payment_status"] == "PAID"
        assert replay.json()["data"]["order_status"] == "PAID"
        assert len(provider.requests) == 1


def test_stale_non_paid_event_cannot_downgrade_paid_order() -> None:
    with make_session() as db:
        _, _, _, _, token = seed(db)
        provider = FakeDOKUProvider()
        client = client_for(db, provider)
        data = client.post("/api/v1/checkout", json=payload(), headers=auth(token)).json()["data"]
        base = dict(
            provider_code=DOKU_PROVIDER_CODE,
            provider_reference=data["payment_reference"],
            amount=data["total_amount"],
        )
        process_provider_webhook(
            db,
            event=ProviderWebhookEvent(
                **base,
                provider_event_id="paid-first",
                status="PAID",
                raw_status="SUCCESS",
            ),
        )
        process_provider_webhook(
            db,
            event=ProviderWebhookEvent(
                **base,
                provider_event_id="stale-pending",
                status="PENDING",
                raw_status="PENDING",
            ),
        )
        assert db.scalar(select(CommercePayment)).status is CommercePaymentStatus.PAID
        assert db.scalar(select(CommerceOrder)).status is CommerceOrderStatus.PAID


class FakeKlikQRISProvider:
    """Fake KlikQRIS MY PG provider that returns payable_amount."""

    provider_code = "KLIKQRIS_MYPG_SANDBOX"

    def __init__(self, *, payable_amount: int | None = 30021, missing_provider_id: bool = False):
        self._payable_amount = payable_amount
        self._missing_provider_id = missing_provider_id
        self.requests: list[PaymentProviderRequest] = []

    def request_payment(self, request: PaymentProviderRequest) -> ProviderPaymentResult:
        self.requests.append(request)
        return ProviderPaymentResult(
            provider_payment_id=(
                None if self._missing_provider_id else request.payment_reference
            ),
            status="PENDING",
            checkout_url="https://klikqris.com/pay/REF",
            qr_payload="QR-UNDER-TEST",
            signature="synthetic-test-signature",
            payable_amount=self._payable_amount,
        )


def test_public_checkout_response_shows_payable_amount() -> None:
    """Public checkout response must show payable_amount from provider."""
    with make_session() as db:
        _, _, _, offer, token = seed(db)
        provider = FakeKlikQRISProvider(payable_amount=30021)
        response = client_for(db, provider).post(
            "/api/v1/checkout", json=payload(), headers=auth(token)
        )
        assert response.status_code == 201
        data = response.json()["data"]
        assert data["total_amount"] == offer.price == 125_000
        assert data["payable_amount"] == 30021
        assert data["checkout_url"].startswith("https://klikqris.com/")
        assert data["qr_payload"] == "QR-UNDER-TEST"
        assert "signature" not in str(data)
        assert "synthetic" not in str(data)


def test_public_checkout_payable_amount_fallback_when_none() -> None:
    """When provider returns None payable_amount, checkout falls back to amount."""
    with make_session() as db:
        _, _, _, offer, token = seed(db)
        provider = FakeKlikQRISProvider(payable_amount=None)
        response = client_for(db, provider).post(
            "/api/v1/checkout", json=payload(), headers=auth(token)
        )
        assert response.status_code == 201
        data = response.json()["data"]
        assert data["payable_amount"] == offer.price


def test_mypg_adapter_checkout_and_verified_webhook_preserve_payable_amount(monkeypatch) -> None:
    """Exercise the real adapter, DTO, prepare/persistence and HTTP webhook path."""
    from app.api.v1.commerce_webhooks import KLIKQRIS_MYPG_NOTIFICATION_ROUTE_PATH
    from app.services.klikqris_mypg_sandbox_adapter import (
        KLIKQRIS_MYPG_SANDBOX_BASE_URL,
        KlikQRISMyPGAdapterConfig,
        KlikQRISMyPGSandboxAdapter,
    )

    merchant = "checkout-regression-merchant"
    signature = "checkout-regression-create-signature"
    api_key = "checkout-regression-api-key"

    class CreateTransport:
        def __init__(self):
            self.requests = []

        def post(self, url, *, headers, payload, timeout_seconds):
            self.requests.append(dict(payload))
            assert payload["amount"] == 30_000
            return {
                "status": True,
                "message": "Transaction Created Successfully",
                "data": {
                    "status": "PENDING",
                    "order_id": payload["order_id"],
                    "amount": "30000.00",
                    "total_amount": "30021.00",
                    "signature": signature,
                    "qris_url": "QR-CHECKOUT-REGRESSION",
                },
            }

    transport = CreateTransport()
    adapter = KlikQRISMyPGSandboxAdapter(
        KlikQRISMyPGAdapterConfig(
            base_url=KLIKQRIS_MYPG_SANDBOX_BASE_URL,
            merchant_id=merchant,
            api_key=SecretStr(api_key),
            timeout_seconds=10,
            sandbox_mode=True,
        ),
        transport,
    )
    monkeypatch.setattr(settings, "klikqris_mypg_sandbox_enabled", True)
    monkeypatch.setattr(settings, "klikqris_mypg_merchant_id", merchant)

    with make_session() as db:
        _, _, _, _, token = seed(db, price=30_000)
        with client_for(db, adapter) as client:
            created = client.post("/api/v1/checkout", json=payload(), headers=auth(token))
            assert created.status_code == 201
            data = created.json()["data"]
            assert data["total_amount"] == 30_000
            assert data["payable_amount"] == 30_021
            assert data["payment_status"] == "PENDING"
            payment = db.scalar(select(CommercePayment))
            payment_id = payment.id
            db.expire_all()
            payment = db.get(CommercePayment, payment_id)
            assert payment.amount == 30_000
            assert payment.payable_amount == 30_021
            assert payment.provider_payment_id == payment.payment_reference
            assert transport.requests[0]["order_id"] == payment.payment_reference
            assert payment.provider_payload["signature"] == signature
            assert payment.status is CommercePaymentStatus.PENDING

            def assert_public_safe(response):
                assert response.status_code in (200, 201)
                exposed = str(response.json())
                for internal in ("provider_payload", "signature", "api_key", signature, api_key):
                    assert internal not in exposed

            assert_public_safe(created)
            webhook = {
                "status": "success",
                "message": "Payment received",
                "data": {
                    "order_id": payment.payment_reference,
                    "amount_request": "30000.00",
                    "amount_paid": "30021.00",
                    "payment_date": "2026-10-04 12:00:00",
                    "status": "SUCCESS",
                    "merchant_id": merchant,
                    "via": "QRIS",
                    "signature": signature,
                },
            }
            route = settings.api_v1_prefix + KLIKQRIS_MYPG_NOTIFICATION_ROUTE_PATH
            for field, incorrect in (
                ("amount_request", "30021.00"),
                ("amount_paid", "30000.00"),
                ("signature", "wrong-create-signature"),
            ):
                wrong = {**webhook, "data": {**webhook["data"], field: incorrect}}
                rejected = client.post(route, json=wrong)
                assert rejected.status_code == (401 if field == "signature" else 400)
                db.expire_all()
                assert db.get(CommercePayment, payment_id).status is CommercePaymentStatus.PENDING
                assert db.scalar(select(CommerceOrder)).status is CommerceOrderStatus.AWAITING_PAYMENT
                assert db.scalar(select(func.count()).select_from(CommercePaymentWebhookEvent)) == 0

            applied = client.post(route, json=webhook)
            assert applied.status_code == 200
            assert applied.json()["outcome"] == "paid-transition-applied"
            db.expire_all()
            assert db.get(CommercePayment, payment_id).status is CommercePaymentStatus.PAID
            assert db.scalar(select(CommerceOrder)).status is CommerceOrderStatus.PAID
            duplicate = client.post(route, json=webhook)
            assert duplicate.status_code == 200
            assert duplicate.json()["outcome"] == "duplicate-event"
            assert db.scalar(select(func.count()).select_from(CommercePaymentWebhookEvent)) == 1

            status = client.get(
                f"/api/v1/checkout/{data['order_reference']}", headers=auth(token)
            )
            assert_public_safe(status)
            assert status.json()["data"]["payable_amount"] == 30_021
            assert status.json()["data"]["payment_status"] == "PAID"
            assert status.json()["data"]["order_status"] == "PAID"
            replay = client.post("/api/v1/checkout", json=payload(), headers=auth(token))
            assert_public_safe(replay)
            assert replay.json()["data"]["replayed"] is True
            assert replay.json()["data"]["payable_amount"] == 30_021
            assert len(transport.requests) == 1
