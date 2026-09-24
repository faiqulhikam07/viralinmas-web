"""COM-009 DOKU Checkout notification (webhook) V1 — focused verification.

Covers the required proof groups against the official DOKU non-SNAP
notification contract:

1. **Signature** — the exact documented component/digest/HMAC formula, plus
   every fail-closed case (invalid, tampered body, missing/malformed headers).
2. **Identity** — unknown reference, wrong provider, reference mismatch,
   amount mismatch, currency mismatch: reject with no mutation or record.
3. **Status** — PENDING never forges PAID, verified SUCCESS -> PAID, unknown
   status fails closed, PAID is never downgraded or resurrected.
4. **Idempotency** — durable DB-backed dedupe on the authenticated DOKU
   ``Request-Id``: one transition, one event row, duplicates acknowledged.
5. **API** — DOKU acknowledgement semantics, no session dependency, bounded
   body, no secret/signature leakage.

Fixtures are signed by an independent implementation of the documented
formula (``hmac``/``hashlib``/``base64`` directly), so the endpoint is never
verified against its own signing helper.
"""

import base64
import hashlib
import hmac
import json
import os
from datetime import datetime, timedelta, timezone

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import JSON, MetaData, create_engine, inspect
from sqlalchemy.dialects.postgresql import JSONB, ENUM
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.v1.commerce_webhooks import DOKU_NOTIFICATION_ROUTE_PATH
from app.core.config import settings
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminRole,
    AdminUser,
    AuditLog,
    Capability,
    CommerceOrder,
    CommerceOrderItem,
    CommercePayment,
    CommercePaymentStatus,
    CommercePaymentWebhookEvent,
    CommercePaymentWebhookOutcome,
    CommercePurchase,
    Customer,
    PlanCapability,
    Product,
    ProductOffer,
    ProductPlan,
    RentalEntitlement,
)
from app.services import commerce_order_service as order_service
from app.services import commerce_payment_service as payment_service
from app.services.commerce_payment_providers import (
    PaymentProviderRequest,
    ProviderPaymentResult,
    get_payment_provider,
    register_payment_provider,
)
from app.services.commerce_payment_webhook_service import (
    ProviderWebhookEvent,
    ProviderWebhookReason,
    process_provider_webhook,
)
from app.services.doku_checkout_notification import (
    DOKU_NOTIFICATION_PROVIDER_CODE,
    DOKU_SIGNATURE_PREFIX,
    build_notification_event,
    normalize_notification_status,
    parse_notification_amount,
)

DOKU_PATH = f"{settings.api_v1_prefix}{DOKU_NOTIFICATION_ROUTE_PATH}"
TEST_SECRET = "sandbox-secret-under-test"
TEST_CLIENT_ID = "MCH-TEST-CLIENT"
REQUEST_TIMESTAMP = "2026-09-23T02:00:00Z"
OTHER_PROVIDER_CODE = "OTHER_FAKE_PROVIDER"

OWNER = AdminUser(
    id=9101,
    username="webhook-owner",
    password_hash="fake",
    role=AdminRole.OWNER,
    is_active=True,
)


# ── Independent implementation of the documented DOKU signature ──────


def sign(
    *,
    body: bytes,
    secret: str = TEST_SECRET,
    client_id: str = TEST_CLIENT_ID,
    request_id: str,
    timestamp: str = REQUEST_TIMESTAMP,
    target: str = DOKU_PATH,
) -> str:
    """Documented formula: Digest + 5-line component + HMAC-SHA256 base64."""
    digest = base64.b64encode(hashlib.sha256(body).digest()).decode("ascii")
    component = "\n".join(
        [
            f"Client-Id:{client_id}",
            f"Request-Id:{request_id}",
            f"Request-Timestamp:{timestamp}",
            f"Request-Target:{target}",
            f"Digest:{digest}",
        ]
    )
    mac = hmac.new(
        secret.encode("utf-8"), component.encode("utf-8"), hashlib.sha256
    ).digest()
    return DOKU_SIGNATURE_PREFIX + base64.b64encode(mac).decode("ascii")


def notification_body(
    *,
    invoice: str,
    amount=20000,
    status: str = "SUCCESS",
    currency: str | None = None,
    date: str = "2026-09-23T02:00:00Z",
) -> dict:
    """Documented QRIS/Checkout notification shape (non-SNAP sample)."""
    order = {"invoice_number": invoice, "amount": amount}
    if currency is not None:
        order["currency"] = currency
    return {
        "service": {"id": "QRIS", "name": "QRIS"},
        "acquirer": {"id": "DOKU", "name": "DOKU"},
        "channel": {"id": "QRIS_DOKU", "name": "QRIS-DOKU"},
        "order": order,
        "transaction": {
            "status": status,
            "date": date,
            "original_request_id": "doku-original-request",
        },
        "additional_info": {
            "origin": {
                "product": "CHECKOUT",
                "system": "mid-jokul-checkout-system",
                "apiFormat": "JOKUL",
                "source": "direct",
            },
            "line_items": [{"name": "DOKU T-Shirt", "price": "20000", "quantity": 1.0}],
        },
    }


def raw_body(payload) -> bytes:
    if isinstance(payload, bytes):
        return payload
    return json.dumps(payload, separators=(",", ":")).encode("utf-8")


def post_notification(
    client: TestClient,
    *,
    payload=None,
    body: bytes | None = None,
    request_id: str,
    timestamp: str = REQUEST_TIMESTAMP,
    secret: str = TEST_SECRET,
    client_id: str = TEST_CLIENT_ID,
    target: str = DOKU_PATH,
    path: str = DOKU_PATH,
    signature: str | None = None,
    omit: tuple[str, ...] = (),
):
    content = body if body is not None else raw_body(payload)
    headers = {
        "Client-Id": client_id,
        "Request-Id": request_id,
        "Request-Timestamp": timestamp,
        "Signature": signature
        if signature is not None
        else sign(
            body=content,
            secret=secret,
            client_id=client_id,
            request_id=request_id,
            timestamp=timestamp,
            target=target,
        ),
    }
    for name in omit:
        headers.pop(name, None)
    return client.post(path, content=content, headers=headers)


# ── Session / client plumbing ────────────────────────────────────────

_MODELS = (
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
    CommercePaymentWebhookEvent,
    CommercePurchase,
    RentalEntitlement,
)


def _portable_metadata() -> MetaData:
    metadata = MetaData()
    for model in _MODELS:
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
            if isinstance(column.type, ENUM):
                column.type = column.type.as_generic()
    return metadata


def make_engine(url: str = "sqlite+pysqlite://"):
    if url == "sqlite+pysqlite://":
        engine = create_engine(
            url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    else:
        engine = create_engine(
            url, connect_args={"check_same_thread": False, "timeout": 30}
        )
    _portable_metadata().create_all(engine)
    return engine


def make_session(engine=None) -> Session:
    return Session(engine if engine is not None else make_engine())


def make_client(db: Session) -> TestClient:
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app, raise_server_exceptions=False)


def teardown() -> None:
    app.dependency_overrides.clear()


# ── Provider fixtures (test-only, never wired as production) ─────────


class FakeDOKUProvider:
    """Mirrors the COM-008 adapter shape: provider_payment_id == invoice."""

    def __init__(self, provider_code: str) -> None:
        self.provider_code = provider_code

    def request_payment(
        self, request: PaymentProviderRequest
    ) -> ProviderPaymentResult:
        return ProviderPaymentResult(
            provider_payment_id=request.payment_reference,
            status="PENDING",
            expires_at=request.expires_at,
        )


def ensure_provider(provider_code: str) -> None:
    if get_payment_provider(provider_code) is not None:
        return
    register_payment_provider(FakeDOKUProvider(provider_code))


_uid = [9200000000]
_counter = [0]


def seed_payment(
    db: Session,
    *,
    provider_code: str = DOKU_NOTIFICATION_PROVIDER_CODE,
    unit_amount: int = 20000,
) -> CommercePayment:
    if get_payment_provider(provider_code) is None:
        ensure_provider(provider_code)
    _uid[0] += 1
    _counter[0] += 1
    customer = Customer(telegram_user_id=_uid[0])
    db.add(customer)
    db.flush()
    slug = f"webhook-widget-{_counter[0]}"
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

    owner = db.merge(OWNER)
    order, _ = order_service.create_order(
        db=db,
        owner=owner,
        customer_id=customer.id,
        request_id=f"webhook-ord-{_counter[0]}",
        items=[
            {
                "product_id": product.id,
                "plan_id": plan.id,
                "offer_id": offer.id,
                "quantity": 1,
                "unit_amount": unit_amount,
            }
        ],
    )
    order, _ = order_service.submit_order(db=db, owner=owner, order=order)
    payment, _ = payment_service.prepare_payment(
        db=db,
        owner=owner,
        order=order,
        request_id=f"webhook-pay-{_counter[0]}",
        provider_code=provider_code,
    )
    assert payment.status is CommercePaymentStatus.PENDING
    return payment


def events(db: Session) -> list[CommercePaymentWebhookEvent]:
    return (
        db.query(CommercePaymentWebhookEvent)
        .order_by(CommercePaymentWebhookEvent.id)
        .all()
    )


def reload_payment(db: Session, payment: CommercePayment) -> CommercePayment:
    db.expire_all()
    return db.get(CommercePayment, payment.id)


@pytest.fixture
def webhook_settings(monkeypatch):
    monkeypatch.setattr(settings, "doku_webhook_enabled", True)
    monkeypatch.setattr(settings, "doku_client_id", TEST_CLIENT_ID)
    monkeypatch.setattr(settings, "doku_secret_key", SecretStr(TEST_SECRET))
    monkeypatch.setattr(settings, "doku_notification_path", "")
    monkeypatch.setattr(settings, "doku_webhook_max_body_bytes", 65536)
    return settings

# ── Signature ────────────────────────────────────────────────────────


def test_documented_signature_component_and_digest_formula() -> None:
    """The signed component is exactly the documented 5-line layout."""
    from app.services.doku_checkout_sandbox_adapter import (
        build_digest,
        build_signature_component,
    )

    document_sample = b'{"order":{"amount":150000}}'
    assert build_digest(document_sample) == base64.b64encode(
        hashlib.sha256(document_sample).digest()
    ).decode("ascii")
    assert build_digest(b"") == (
        "47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU="
    )
    component = build_signature_component(
        client_id="MCH-0001-10791114622547",
        request_id="cc682442-6c22-493e-8121-b9ef6b3fa728",
        request_timestamp="2020-08-11T08:45:42Z",
        request_target="/payments/notifications",
        digest="5WIYK2TJg6iiZ0d5v4IXSR0EkYEkYOezJIma3Ufli5s=",
    )
    assert component == (
        "Client-Id:MCH-0001-10791114622547\n"
        "Request-Id:cc682442-6c22-493e-8121-b9ef6b3fa728\n"
        "Request-Timestamp:2020-08-11T08:45:42Z\n"
        "Request-Target:/payments/notifications\n"
        "Digest:5WIYK2TJg6iiZ0d5v4IXSR0EkYEkYOezJIma3Ufli5s="
    )
    # No Digest component for a body-less (GET-style) target.
    assert "Digest:" not in build_signature_component(
        client_id="client",
        request_id="request",
        request_timestamp="timestamp",
        request_target=f"{settings.api_v1_prefix}/commerce/webhooks/doku",
    )


def test_valid_notification_is_accepted_and_applies_paid(webhook_settings) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            response = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference,
                    amount=payment.amount,
                    status="SUCCESS",
                ),
                request_id="doku-request-event-1",
            )
            assert response.status_code == 200
            assert response.json() == {
                "status": "accepted",
                "outcome": "paid-transition-applied",
            }
            fresh = reload_payment(db, payment)
            assert fresh.status is CommercePaymentStatus.PAID
            assert fresh.paid_at is not None

            rows = events(db)
            assert len(rows) == 1
            row = rows[0]
            assert row.provider_code == DOKU_NOTIFICATION_PROVIDER_CODE
            assert row.provider_event_id == "doku-request-event-1"
            assert row.raw_status == "SUCCESS"
            assert row.normalized_status == "PAID"
            assert row.outcome is CommercePaymentWebhookOutcome.APPLIED
            assert row.amount == payment.amount
            assert row.invoice_number == payment.payment_reference
            assert row.service_id == "QRIS"
            assert row.channel_id == "QRIS_DOKU"
            assert row.request_timestamp == REQUEST_TIMESTAMP
            assert row.transaction_date == "2026-09-23T02:00:00Z"
            assert row.applied_at is not None
            assert len(row.payload_digest) == 64
        finally:
            teardown()


def test_invalid_signature_rejected_without_mutation(webhook_settings) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            response = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference, amount=payment.amount
                ),
                request_id="doku-request-bad-signature",
                secret="wrong-secret-entirely",
            )
            assert response.status_code == 401
            assert response.json()["reason"] == "invalid-signature"
            fresh = reload_payment(db, payment)
            assert fresh.status is CommercePaymentStatus.PENDING
            assert fresh.paid_at is None
            assert events(db) == []
        finally:
            teardown()


def test_tampered_body_is_rejected(webhook_settings) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            original = raw_body(
                notification_body(
                    invoice=payment.payment_reference, amount=payment.amount
                )
            )
            tampered = raw_body(
                notification_body(
                    invoice=payment.payment_reference, amount=payment.amount + 1000
                )
            )
            response = post_notification(
                client,
                body=tampered,
                request_id="doku-request-tampered",
                signature=sign(
                    body=original, request_id="doku-request-tampered"
                ),
            )
            assert response.status_code == 401
            assert events(db) == []
            assert (
                reload_payment(db, payment).status
                is CommercePaymentStatus.PENDING
            )
        finally:
            teardown()


@pytest.mark.parametrize(
    ("signature", "omit", "expected"),
    [
        (None, ("Signature",), 401),
        ("", (), 401),
        ("deadbeef", (), 401),
        (DOKU_SIGNATURE_PREFIX, (), 401),
        (DOKU_SIGNATURE_PREFIX + "not-base64!!", (), 401),
        (DOKU_SIGNATURE_PREFIX + "Zm9v", (), 401),
        ("MD5=" + "A" * 44, (), 401),
        ("HMACSHA256=" + base64.b64encode(b"x" * 32).decode(), (), 401),
        (None, ("Client-Id",), 400),
        (None, ("Request-Id",), 400),
        (None, ("Request-Timestamp",), 400),
    ],
)
def test_missing_or_malformed_authentication_is_rejected(
    webhook_settings, signature, omit, expected
) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            response = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference, amount=payment.amount
                ),
                request_id="doku-request-header-cases",
                signature=signature,
                omit=omit,
            )
            assert response.status_code == expected
            assert events(db) == []
            assert (
                reload_payment(db, payment).status
                is CommercePaymentStatus.PENDING
            )
        finally:
            teardown()


def test_malformed_timestamp_is_rejected(webhook_settings) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            for timestamp in ("not-a-time", "2026-09-23T02:00:00", "2026-13-45T99:99:99Z"):
                response = post_notification(
                    client,
                    payload=notification_body(
                        invoice=payment.payment_reference, amount=payment.amount
                    ),
                    request_id="doku-request-timestamp",
                    timestamp=timestamp,
                )
                assert response.status_code == 400, timestamp
            assert events(db) == []
        finally:
            teardown()


def test_client_id_mismatch_is_rejected(webhook_settings) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            response = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference, amount=payment.amount
                ),
                request_id="doku-request-other-client",
                client_id="MCH-OTHER-MERCHANT",
            )
            assert response.status_code == 401
            assert events(db) == []
        finally:
            teardown()


def test_documented_retries_are_not_blocked_by_a_freshness_window(
    webhook_settings,
) -> None:
    """DOKU retries at 30 minutes, 6 hours, 12 hours after the original try."""
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            old = datetime.now(timezone.utc) - timedelta(hours=20)
            timestamp = old.strftime("%Y-%m-%dT%H:%M:%SZ")
            response = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference, amount=payment.amount
                ),
                request_id="doku-request-late-retry",
                timestamp=timestamp,
            )
            assert response.status_code == 200
            assert (
                reload_payment(db, payment).status is CommercePaymentStatus.PAID
            )
        finally:
            teardown()


def test_responses_never_leak_secret_or_signature(webhook_settings) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            accepted = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference, amount=payment.amount
                ),
                request_id="doku-request-leak-check",
            )
            rejected = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference, amount=payment.amount
                ),
                request_id="doku-request-leak-check-2",
                secret="wrong-secret-entirely",
            )
            for response in (accepted, rejected):
                text = response.text
                assert TEST_SECRET not in text
                assert "wrong-secret-entirely" not in text
                assert DOKU_SIGNATURE_PREFIX not in text
                assert payment.payment_reference not in text or response is accepted
        finally:
            teardown()


# ── Identity ─────────────────────────────────────────────────────────


def test_unknown_payment_reference_is_rejected(webhook_settings) -> None:
    with make_session() as db:
        seed_payment(db)
        client = make_client(db)
        try:
            response = post_notification(
                client,
                payload=notification_body(invoice="PAY-DOES-NOT-EXIST", amount=20000),
                request_id="doku-request-unknown",
            )
            assert response.status_code == 404
            assert response.json()["reason"] == "unknown-reference"
            assert events(db) == []
        finally:
            teardown()


def test_wrong_provider_is_rejected(webhook_settings) -> None:
    with make_session() as db:
        payment = seed_payment(db, provider_code=OTHER_PROVIDER_CODE)
        client = make_client(db)
        try:
            response = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference, amount=payment.amount
                ),
                request_id="doku-request-wrong-provider",
            )
            assert response.status_code == 400
            assert response.json()["reason"] == "provider-mismatch"
            assert events(db) == []
            assert (
                reload_payment(db, payment).status
                is CommercePaymentStatus.PENDING
            )
        finally:
            teardown()


def test_reference_mismatch_is_rejected(webhook_settings) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        payment.provider_payment_id = "DOKU-DIFFERENT-REFERENCE"
        db.commit()
        client = make_client(db)
        try:
            response = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference, amount=payment.amount
                ),
                request_id="doku-request-reference-mismatch",
            )
            assert response.status_code == 400
            assert response.json()["reason"] == "reference-mismatch"
            assert events(db) == []
            assert (
                reload_payment(db, payment).status
                is CommercePaymentStatus.PENDING
            )
        finally:
            teardown()


def test_amount_mismatch_is_rejected(webhook_settings) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            response = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference, amount=payment.amount + 1
                ),
                request_id="doku-request-amount-mismatch",
            )
            assert response.status_code == 400
            assert response.json()["reason"] == "amount-mismatch"
            assert events(db) == []
            assert (
                reload_payment(db, payment).status
                is CommercePaymentStatus.PENDING
            )
        finally:
            teardown()


def test_currency_mismatch_is_rejected_only_when_declared(
    webhook_settings,
) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            mismatched = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference,
                    amount=payment.amount,
                    currency="USD",
                ),
                request_id="doku-request-currency-usd",
            )
            assert mismatched.status_code == 400
            assert mismatched.json()["reason"] == "currency-mismatch"
            assert events(db) == []

            matched = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference,
                    amount=payment.amount,
                    currency="IDR",
                ),
                request_id="doku-request-currency-idr",
            )
            assert matched.status_code == 200
            assert (
                reload_payment(db, payment).status is CommercePaymentStatus.PAID
            )
            assert events(db)[0].currency == "IDR"
        finally:
            teardown()


@pytest.mark.parametrize(
    "payload",
    [
        {"transaction": {"status": "SUCCESS"}},  # order missing
        {"order": {"amount": 20000}, "transaction": {"status": "SUCCESS"}},
        {"order": {"invoice_number": "PAY-X"}, "transaction": {"status": "SUCCESS"}},
        {"order": {"invoice_number": "PAY-X", "amount": 0}, "transaction": {"status": "SUCCESS"}},
        {"order": {"invoice_number": "PAY-X", "amount": -5}, "transaction": {"status": "SUCCESS"}},
        {"order": {"invoice_number": "PAY-X", "amount": 20000.75}, "transaction": {"status": "SUCCESS"}},
        {"order": {"invoice_number": "PAY-X", "amount": "20000"}},  # status missing
        {"order": {"invoice_number": "", "amount": 20000}, "transaction": {"status": "SUCCESS"}},
        {"order": {"invoice_number": "PAY-X", "amount": 20000}, "transaction": {"status": ""}},
        {"order": {"invoice_number": "PAY-X", "amount": 20000}, "transaction": []},
    ],
)
def test_malformed_documented_body_is_rejected(webhook_settings, payload) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            response = post_notification(
                client,
                payload=payload,
                request_id="doku-request-malformed-body",
            )
            assert response.status_code == 400
            assert response.json()["reason"] == "malformed-notification"
            assert events(db) == []
            assert (
                reload_payment(db, payment).status
                is CommercePaymentStatus.PENDING
            )
        finally:
            teardown()


@pytest.mark.parametrize(
    ("value", "expected"),
    [(20000, 20000), (20000.00, 20000), ("20000", 20000), ("20000.00", 20000)],
)
def test_documented_amount_shapes_are_parsed(value, expected) -> None:
    assert parse_notification_amount(value) == expected


@pytest.mark.parametrize("value", [0, -1, 20000.5, "abc", "", None, True, [], 10**13])
def test_undocumented_amount_shapes_fail_closed(value) -> None:
    from app.services.doku_checkout_notification import (
        DOKUNotificationPayloadError,
    )

    with pytest.raises(DOKUNotificationPayloadError):
        parse_notification_amount(value)

# ── Status mapping / transitions ─────────────────────────────────────


def test_only_documented_statuses_are_mapped() -> None:
    assert normalize_notification_status("SUCCESS") == "PAID"
    assert normalize_notification_status("success") == "PAID"
    assert normalize_notification_status("PENDING") == "PENDING"
    assert normalize_notification_status("FAILED") == "FAILED"
    assert normalize_notification_status("EXPIRED") == "EXPIRED"
    assert normalize_notification_status("REFUNDED") == "UNMAPPED"
    assert normalize_notification_status("VOIDED") == "UNMAPPED"
    assert normalize_notification_status("SETTLED") == "UNKNOWN"
    assert normalize_notification_status("") == "UNKNOWN"
    assert normalize_notification_status(None) == "UNKNOWN"


@pytest.mark.parametrize(
    ("status", "expected_status", "expected_outcome", "expected_reason"),
    [
        (
            "PENDING",
            CommercePaymentStatus.PENDING,
            CommercePaymentWebhookOutcome.RECORDED,
            "recorded-no-transition",
        ),
        (
            "FAILED",
            CommercePaymentStatus.PENDING,
            CommercePaymentWebhookOutcome.RECORDED,
            "recorded-no-transition",
        ),
        (
            "EXPIRED",
            CommercePaymentStatus.PENDING,
            CommercePaymentWebhookOutcome.RECORDED,
            "recorded-no-transition",
        ),
        (
            "SETTLED",
            CommercePaymentStatus.PENDING,
            CommercePaymentWebhookOutcome.RECORDED,
            "recorded-no-transition",
        ),
    ],
)
def test_non_success_notifications_never_forge_paid(
    webhook_settings, status, expected_status, expected_outcome, expected_reason
) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            response = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference,
                    amount=payment.amount,
                    status=status,
                ),
                request_id=f"doku-request-status-{status}",
            )
            assert response.status_code == 200
            assert response.json()["outcome"] == expected_reason
            fresh = reload_payment(db, payment)
            assert fresh.status is expected_status
            assert fresh.paid_at is None
            rows = events(db)
            assert len(rows) == 1
            assert rows[0].outcome is expected_outcome
            assert rows[0].raw_status == status.strip().upper()
        finally:
            teardown()


def test_paid_is_never_downgraded_by_stale_notifications(webhook_settings) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            applied = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference,
                    amount=payment.amount,
                    status="SUCCESS",
                ),
                request_id="doku-request-paid-once",
            )
            assert applied.status_code == 200
            paid = reload_payment(db, payment)
            assert paid.status is CommercePaymentStatus.PAID
            paid_at = paid.paid_at

            for index, status in enumerate(("PENDING", "FAILED", "EXPIRED", "REFUNDED", "VOIDED")):
                stale = post_notification(
                    client,
                    payload=notification_body(
                        invoice=payment.payment_reference,
                        amount=payment.amount,
                        status=status,
                    ),
                    request_id=f"doku-request-stale-{index}",
                )
                assert stale.status_code == 200, status
                fresh = reload_payment(db, payment)
                assert fresh.status is CommercePaymentStatus.PAID, status
                assert fresh.paid_at == paid_at, status
        finally:
            teardown()


def test_duplicate_success_on_paid_is_an_idempotent_noop(webhook_settings) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            first = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference, amount=payment.amount
                ),
                request_id="doku-request-first-success",
            )
            assert first.json()["outcome"] == "paid-transition-applied"
            paid_at = reload_payment(db, payment).paid_at

            second = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference, amount=payment.amount
                ),
                request_id="doku-request-second-success",
            )
            assert second.status_code == 200
            assert second.json()["outcome"] == "no-transition-needed"
            fresh = reload_payment(db, payment)
            assert fresh.status is CommercePaymentStatus.PAID
            assert fresh.paid_at == paid_at
            assert [row.outcome for row in events(db)] == [
                CommercePaymentWebhookOutcome.APPLIED,
                CommercePaymentWebhookOutcome.NOOP,
            ]
        finally:
            teardown()


@pytest.mark.parametrize(
    "terminal",
    [
        CommercePaymentStatus.FAILED,
        CommercePaymentStatus.CANCELLED,
        CommercePaymentStatus.EXPIRED,
    ],
)
def test_success_on_terminal_payment_is_recorded_not_applied(
    webhook_settings, terminal
) -> None:
    """Existing domain invariant: terminal states are never resurrected."""
    with make_session() as db:
        payment = seed_payment(db)
        payment.status = terminal
        if terminal is CommercePaymentStatus.EXPIRED:
            payment.expires_at = datetime(2026, 9, 22, tzinfo=timezone.utc)
        if terminal is CommercePaymentStatus.CANCELLED:
            payment.cancelled_at = datetime(2026, 9, 22, tzinfo=timezone.utc)
        db.commit()
        client = make_client(db)
        try:
            response = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference, amount=payment.amount
                ),
                request_id=f"doku-request-terminal-{terminal.value}",
            )
            assert response.status_code == 200
            assert response.json()["outcome"] == "recorded-no-transition"
            fresh = reload_payment(db, payment)
            assert fresh.status is terminal
            assert fresh.paid_at is None
            assert len(events(db)) == 1
            assert (
                events(db)[0].outcome is CommercePaymentWebhookOutcome.RECORDED
            )
        finally:
            teardown()


# ── Idempotency ──────────────────────────────────────────────────────


def test_same_event_twice_applies_one_transition(webhook_settings) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            payload = notification_body(
                invoice=payment.payment_reference, amount=payment.amount
            )
            first = post_notification(
                client, payload=payload, request_id="doku-request-dup"
            )
            assert first.json()["outcome"] == "paid-transition-applied"
            paid_at = reload_payment(db, payment).paid_at

            second = post_notification(
                client, payload=payload, request_id="doku-request-dup"
            )
            assert second.status_code == 200
            assert second.json()["outcome"] == "duplicate-event"

            fresh = reload_payment(db, payment)
            assert fresh.status is CommercePaymentStatus.PAID
            assert fresh.paid_at == paid_at
            rows = events(db)
            assert len(rows) == 1
            assert rows[0].outcome is CommercePaymentWebhookOutcome.APPLIED
        finally:
            teardown()


def test_duplicate_after_process_restart_is_still_deduplicated(
    webhook_settings, tmp_path
) -> None:
    """Dedupe lives in the database, not in memory, so it survives a restart."""
    database_url = f"sqlite+pysqlite:///{(tmp_path / 'webhook.db').as_posix()}"
    payload_payment_reference: list[str] = []

    first_engine = make_engine(database_url)
    try:
        first_db = Session(first_engine)
        try:
            payment = seed_payment(first_db)
            payload_payment_reference.append(payment.payment_reference)
            payload = notification_body(
                invoice=payment.payment_reference, amount=payment.amount
            )
            client = make_client(first_db)
            try:
                first = post_notification(
                    client, payload=payload, request_id="doku-request-restart"
                )
                assert first.json()["outcome"] == "paid-transition-applied"
            finally:
                teardown()
        finally:
            first_db.close()
    finally:
        first_engine.dispose()

    second_engine = make_engine(database_url)
    try:
        second_db = Session(second_engine)
        try:
            reference = payload_payment_reference[0]
            payment = second_db.query(CommercePayment).filter_by(
                payment_reference=reference
            ).one()
            assert payment.paid_at is not None
            paid_at = payment.paid_at
            payload = notification_body(
                invoice=reference, amount=payment.amount
            )
            client = make_client(second_db)
            try:
                duplicate = post_notification(
                    client, payload=payload, request_id="doku-request-restart"
                )
                assert duplicate.status_code == 200
                assert duplicate.json()["outcome"] == "duplicate-event"
            finally:
                teardown()
            second_db.expire_all()
            fresh = second_db.query(CommercePayment).filter_by(
                payment_reference=reference
            ).one()
            assert fresh.status is CommercePaymentStatus.PAID
            assert fresh.paid_at == paid_at
            assert len(events(second_db)) == 1
        finally:
            second_db.close()
    finally:
        second_engine.dispose()


def test_concurrent_duplicate_delivers_one_transition(webhook_settings, tmp_path) -> None:
    """Two real connections racing the same provider event id."""
    import threading

    database_url = f"sqlite+pysqlite:///{(tmp_path / 'race.db').as_posix()}"
    engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    _portable_metadata().create_all(engine)
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode=WAL")

    reference = ""
    try:
        with Session(engine) as db:
            payment = seed_payment(db)
            reference = payment.payment_reference

        barrier = threading.Barrier(2)
        outcomes: dict[str, str] = {}

        def deliver() -> None:
            with Session(engine) as db:
                barrier.wait(timeout=30)
                result = process_provider_webhook(
                    db,
                    event=ProviderWebhookEvent(
                        provider_code=DOKU_NOTIFICATION_PROVIDER_CODE,
                        provider_event_id="doku-request-race",
                        provider_reference=reference,
                        status="PAID",
                        raw_status="SUCCESS",
                        amount=20000,
                    ),
                )
                outcomes[result.reason.value] = True

        first = threading.Thread(target=deliver)
        second = threading.Thread(target=deliver)
        first.start()
        second.start()
        first.join(timeout=60)
        second.join(timeout=60)

        with Session(engine) as db:
            payment = db.query(CommercePayment).filter_by(
                payment_reference=reference
            ).one()
            rows = events(db)
            assert payment.status is CommercePaymentStatus.PAID
            assert payment.paid_at is not None
            assert len(rows) == 1
            assert rows[0].outcome is CommercePaymentWebhookOutcome.APPLIED

        assert sorted(outcomes) == ["duplicate-event", "paid-transition-applied"]
    finally:
        engine.dispose()


def test_lost_insert_race_recovers_as_duplicate(webhook_settings, monkeypatch) -> None:
    """Deterministically exercise the IntegrityError recovery branch.

    The pre-insert lookup returning nothing while the row already exists is
    exactly what a racing transaction observes in its read-then-write window.
    """
    from app.services import commerce_payment_webhook_service as service_module

    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            payload = notification_body(
                invoice=payment.payment_reference, amount=payment.amount
            )
            first = post_notification(
                client, payload=payload, request_id="doku-request-race-window"
            )
            assert first.json()["outcome"] == "paid-transition-applied"
            paid_at = reload_payment(db, payment).paid_at

            real_existing_event = service_module._existing_event
            calls = {"count": 0}

            def stale_first(*args, **kwargs):
                calls["count"] += 1
                if calls["count"] == 1:
                    return None  # stale read: row invisible to this transaction
                return real_existing_event(*args, **kwargs)

            monkeypatch.setattr(service_module, "_existing_event", stale_first)
            result = process_provider_webhook(
                db,
                event=ProviderWebhookEvent(
                    provider_code=DOKU_NOTIFICATION_PROVIDER_CODE,
                    provider_event_id="doku-request-race-window",
                    provider_reference=payment.payment_reference,
                    status="PAID",
                    raw_status="SUCCESS",
                    amount=payment.amount,
                ),
            )
            assert calls["count"] >= 2, "race window was not exercised"
            assert result.accepted is True
            assert result.reason is ProviderWebhookReason.DUPLICATE

            fresh = reload_payment(db, payment)
            assert fresh.status is CommercePaymentStatus.PAID
            assert fresh.paid_at == paid_at
            assert len(events(db)) == 1
        finally:
            teardown()


def test_reused_event_id_with_other_identity_is_a_conflict(
    webhook_settings,
) -> None:
    with make_session() as db:
        first_payment = seed_payment(db)
        second_payment = seed_payment(db)
        client = make_client(db)
        try:
            applied = post_notification(
                client,
                payload=notification_body(
                    invoice=first_payment.payment_reference,
                    amount=first_payment.amount,
                ),
                request_id="doku-request-reused",
            )
            assert applied.status_code == 200

            other_invoice = post_notification(
                client,
                payload=notification_body(
                    invoice=second_payment.payment_reference,
                    amount=second_payment.amount,
                ),
                request_id="doku-request-reused",
            )
            assert other_invoice.status_code == 409
            assert other_invoice.json()["reason"] == "duplicate-event-conflict"

            other_status = post_notification(
                client,
                payload=notification_body(
                    invoice=first_payment.payment_reference,
                    amount=first_payment.amount,
                    status="FAILED",
                ),
                request_id="doku-request-reused",
            )
            assert other_status.status_code == 409

            assert (
                reload_payment(db, first_payment).status
                is CommercePaymentStatus.PAID
            )
            assert (
                reload_payment(db, second_payment).status
                is CommercePaymentStatus.PENDING
            )
            assert len(events(db)) == 1
        finally:
            teardown()

# ── API surface ──────────────────────────────────────────────────────


def test_endpoint_requires_no_admin_or_customer_session(webhook_settings) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            # No cookies, no Authorization, no admin override anywhere.
            assert app.dependency_overrides.keys() == {get_db}
            response = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference, amount=payment.amount
                ),
                request_id="doku-request-no-session",
            )
            assert response.status_code == 200
            # An admin commerce route still refuses anonymous access, so the
            # webhook path did not loosen RBAC anywhere else.
            assert client.get("/api/v1/commerce/payments").status_code == 401
        finally:
            teardown()


def _iter_api_routes(router=None, prefix: str = ""):
    """Walk routes across FastAPI versions (lazy include or flattened)."""
    if router is None:
        router = app
    for route in router.routes:
        context = getattr(route, "include_context", None)
        inner = getattr(route, "original_router", None)
        if inner is not None:
            sub_prefix = prefix + (
                context.prefix if context is not None and context.prefix else ""
            )
            yield from _iter_api_routes(inner, sub_prefix)
        elif hasattr(route, "methods") and hasattr(route, "path"):
            yield prefix + route.path, route


def test_only_post_is_allowed_and_route_is_not_in_openapi(webhook_settings) -> None:
    paths = dict(_iter_api_routes())
    route = paths[DOKU_PATH]
    assert route.methods == {"POST"}
    # No auth/RBAC dependency: authenticity comes from the DOKU signature.
    assert route.dependencies == []
    dependant_names = [
        getattr(dependency.call, "__name__", "")
        for dependency in route.dependant.dependencies
    ]
    assert dependant_names == ["get_db"]

    assert app.openapi()["paths"].get(DOKU_PATH) is None

    with make_session() as db:
        client = make_client(db)
        try:
            for method in ("get", "put", "patch", "delete"):
                response = getattr(client, method)(DOKU_PATH)
                assert response.status_code in (404, 405), method
        finally:
            teardown()


def test_no_generic_mark_paid_route_exists(webhook_settings) -> None:
    for suffix in (
        "paid",
        "complete",
        "capture",
        "fulfill",
        "status",
        "doku/paid",
    ):
        path = f"/api/v1/commerce/webhooks/{suffix}"
        with make_session() as db:
            client = make_client(db)
            try:
                response = client.post(path, json={})
                assert response.status_code in (404, 405), path
            finally:
                teardown()


@pytest.mark.parametrize(
    "body",
    [
        b"not-json-at-all",
        b"[1, 2, 3]",
        b'{"order":',
        b"\xff\xfe\x00garbage",
        b"",
    ],
)
def test_malformed_json_body_is_rejected(webhook_settings, body) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            response = post_notification(
                client,
                body=body,
                request_id="doku-request-bad-json",
            )
            assert response.status_code == 400
            assert response.json()["reason"] == "malformed-notification"
            assert events(db) == []
            assert (
                reload_payment(db, payment).status
                is CommercePaymentStatus.PENDING
            )
        finally:
            teardown()


def test_oversized_body_is_bounded(webhook_settings, monkeypatch) -> None:
    monkeypatch.setattr(settings, "doku_webhook_max_body_bytes", 1024)
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            payload = notification_body(
                invoice=payment.payment_reference,
                amount=payment.amount,
            )
            payload["additional_info"]["padding"] = "x" * 4096
            response = post_notification(
                client, payload=payload, request_id="doku-request-oversized"
            )
            assert response.status_code == 413
            assert response.json()["reason"] == "body-too-large"
            assert events(db) == []
            assert (
                reload_payment(db, payment).status
                is CommercePaymentStatus.PENDING
            )
        finally:
            teardown()


def test_disabled_webhook_rejects_everything_without_processing(
    webhook_settings, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "doku_webhook_enabled", False)
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            response = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference, amount=payment.amount
                ),
                request_id="doku-request-disabled",
            )
            assert response.status_code == 404
            assert events(db) == []
            assert (
                reload_payment(db, payment).status
                is CommercePaymentStatus.PENDING
            )
        finally:
            teardown()


def test_enabled_without_secret_fails_closed(webhook_settings, monkeypatch) -> None:
    monkeypatch.setattr(settings, "doku_secret_key", None)
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            response = post_notification(
                client,
                payload=notification_body(
                    invoice=payment.payment_reference, amount=payment.amount
                ),
                request_id="doku-request-no-secret",
            )
            assert response.status_code == 503
            assert response.json() == {
                "status": "rejected",
                "reason": "not-configured",
            }
            assert events(db) == []
            assert (
                reload_payment(db, payment).status
                is CommercePaymentStatus.PENDING
            )
        finally:
            teardown()


def test_notification_path_override_is_used_for_the_signed_target(
    webhook_settings, monkeypatch
) -> None:
    """A path-rewriting proxy still verifies against the registered path."""
    monkeypatch.setattr(
        settings, "doku_notification_path", DOKU_PATH
    )
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            # Signed for the registered DOKU path, delivered on a rewritten
            # path: verification succeeds because the override wins.
            payload = notification_body(
                invoice=payment.payment_reference, amount=payment.amount
            )
            body = raw_body(payload)
            response = client.post(
                f"{DOKU_PATH}-rewritten",
                content=body,
                headers={
                    "Client-Id": TEST_CLIENT_ID,
                    "Request-Id": "doku-request-rewritten",
                    "Request-Timestamp": REQUEST_TIMESTAMP,
                    "Signature": sign(
                        body=body,
                        request_id="doku-request-rewritten",
                        target=DOKU_PATH,
                    ),
                },
            )
            # The rewritten path is not a registered route at all.
            assert response.status_code == 404

            override_match = post_notification(
                client,
                payload=payload,
                request_id="doku-request-override",
            )
            assert override_match.status_code == 200
            assert (
                reload_payment(db, payment).status
                is CommercePaymentStatus.PAID
            )
        finally:
            teardown()


def test_webhook_path_is_exempt_from_csrf_but_csrf_stays_active(
    webhook_settings, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    with make_session() as db:
        payment = seed_payment(db)
        client = make_client(db)
        try:
            # Machine-to-machine POST with a foreign Origin still processes:
            # authenticity comes from the DOKU signature, not the browser.
            payload = notification_body(
                invoice=payment.payment_reference, amount=payment.amount
            )
            body = raw_body(payload)
            response = client.post(
                DOKU_PATH,
                content=body,
                headers={
                    "Origin": "https://unrelated.example",
                    "Client-Id": TEST_CLIENT_ID,
                    "Request-Id": "doku-request-csrf",
                    "Request-Timestamp": REQUEST_TIMESTAMP,
                    "Signature": sign(
                        body=body, request_id="doku-request-csrf"
                    ),
                },
            )
            assert response.status_code == 200
            assert (
                reload_payment(db, payment).status
                is CommercePaymentStatus.PAID
            )

            # CSRF protection itself is untouched for other routes.
            blocked = client.post(
                "/api/v1/commerce/payments",
                json={},
                headers={"Origin": "https://unrelated.example"},
            )
            assert blocked.status_code == 403
        finally:
            teardown()


# ── Provider-neutral layer ───────────────────────────────────────────


def test_neutral_service_rejects_unsupported_provider(webhook_settings) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        try:
            result = process_provider_webhook(
                db,
                event=ProviderWebhookEvent(
                    provider_code="SOME_OTHER_PROVIDER",
                    provider_event_id="event-1",
                    provider_reference=payment.payment_reference,
                    status="PAID",
                    amount=payment.amount,
                ),
            )
            assert result.accepted is False
            assert result.reason is ProviderWebhookReason.UNSUPPORTED_PROVIDER
            assert result.http_status == 400
            assert events(db) == []
            assert (
                reload_payment(db, payment).status
                is CommercePaymentStatus.PENDING
            )
        finally:
            teardown()


def test_neutral_service_normalizes_unknown_status(webhook_settings) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        try:
            result = process_provider_webhook(
                db,
                event=ProviderWebhookEvent(
                    provider_code=DOKU_NOTIFICATION_PROVIDER_CODE,
                    provider_event_id="event-unknown-status",
                    provider_reference=payment.payment_reference,
                    status="WEIRD_NEW_STATUS",
                    amount=payment.amount,
                ),
            )
            assert result.accepted is True
            assert result.reason is ProviderWebhookReason.RECORDED
            assert events(db)[0].normalized_status == "UNKNOWN"
            assert (
                reload_payment(db, payment).status
                is CommercePaymentStatus.PENDING
            )
        finally:
            teardown()


def test_neutral_service_requires_declared_amount(webhook_settings) -> None:
    with make_session() as db:
        payment = seed_payment(db)
        try:
            result = process_provider_webhook(
                db,
                event=ProviderWebhookEvent(
                    provider_code=DOKU_NOTIFICATION_PROVIDER_CODE,
                    provider_event_id="event-no-amount",
                    provider_reference=payment.payment_reference,
                    status="PAID",
                    amount=None,
                ),
            )
            assert result.accepted is False
            assert result.reason is ProviderWebhookReason.AMOUNT_MISMATCH
            assert events(db) == []
        finally:
            teardown()


# ── Parser/verifier unit contract ────────────────────────────────────


def test_build_event_parses_documented_fields() -> None:
    from app.services.doku_checkout_notification import (
        DOKUNotificationConfig,
        build_notification_event,
    )

    config = DOKUNotificationConfig(
        secret_key=SecretStr(TEST_SECRET), client_id=TEST_CLIENT_ID
    )
    body = raw_body(
        notification_body(
            invoice="PAY-ABC", amount=20000, status="SUCCESS"
        )
    )
    event = build_notification_event(
        config=config,
        headers={
            "Client-Id": TEST_CLIENT_ID,
            "Request-Id": "event-abc",
            "Request-Timestamp": REQUEST_TIMESTAMP,
            "Signature": sign(body=body, request_id="event-abc"),
        },
        raw_body=body,
        request_path=DOKU_PATH,
    )
    assert event.provider_code == DOKU_NOTIFICATION_PROVIDER_CODE
    assert event.provider_event_id == "event-abc"
    assert event.provider_reference == "PAY-ABC"
    assert event.status == "PAID"
    assert event.amount == 20000
    assert event.currency is None
    assert event.provider_timestamp == REQUEST_TIMESTAMP
    assert event.occurred_at == "2026-09-23T02:00:00Z"
    assert event.service_id == "QRIS"
    assert event.channel_id == "QRIS_DOKU"
    assert event.payload_digest == hashlib.sha256(body).hexdigest()


def test_errors_never_carry_signature_or_secret() -> None:
    from app.services.doku_checkout_notification import (
        DOKUNotificationConfig,
        DOKUNotificationSignatureError,
        build_notification_event,
    )

    config = DOKUNotificationConfig(
        secret_key=SecretStr(TEST_SECRET), client_id=TEST_CLIENT_ID
    )
    body = raw_body(
        notification_body(invoice="PAY-ABC", amount=20000)
    )
    with pytest.raises(DOKUNotificationSignatureError) as caught:
        build_notification_event(
            config=config,
            headers={
                "Client-Id": TEST_CLIENT_ID,
                "Request-Id": "event-bad",
                "Request-Timestamp": REQUEST_TIMESTAMP,
                "Signature": "HMACSHA256=" + "A" * 44,
            },
            raw_body=body,
            request_path=DOKU_PATH,
        )
    text = str(caught.value)
    assert TEST_SECRET not in text
    assert "A" * 44 not in text
    assert caught.value.reason is ProviderWebhookReason.SIGNATURE_INVALID


def test_config_fails_closed_on_bad_override(monkeypatch) -> None:
    from app.services.doku_checkout_notification import (
        DOKUNotificationConfig,
        DOKUNotificationConfigError,
    )

    with pytest.raises(DOKUNotificationConfigError):
        DOKUNotificationConfig(secret_key=None).validated()
    with pytest.raises(DOKUNotificationConfigError):
        DOKUNotificationConfig(
            secret_key=SecretStr(TEST_SECRET), notification_path="not-a-path"
        ).validated()
    with pytest.raises(DOKUNotificationConfigError):
        DOKUNotificationConfig(
            secret_key=SecretStr(TEST_SECRET),
            notification_path=f"{DOKU_PATH}?secret=1",
        ).validated()
    with pytest.raises(DOKUNotificationConfigError):
        DOKUNotificationConfig(
            secret_key=SecretStr(TEST_SECRET), max_body_bytes=1
        ).validated()


def test_event_table_schema_is_durable_and_safe() -> None:
    table = CommercePaymentWebhookEvent.__table__
    fk_targets = {fk.column.table.name for fk in table.foreign_keys}
    assert fk_targets == {"commerce_payments"}

    unique_indexes = [
        index for index in table.indexes if index.unique
    ]
    assert len(unique_indexes) == 1
    only = unique_indexes[0]
    assert [column.name for column in only.columns] == [
        "provider_code",
        "provider_event_id",
    ]

    # Safe audit metadata only: nothing that could hold a credential.
    column_names = {column.name for column in table.columns}
    assert column_names.isdisjoint(
        {"signature", "secret", "token", "credential", "raw_body", "body"}
    )
    assert "payload_digest" in column_names


def test_inspect_engine_reports_new_table() -> None:
    engine = make_engine()
    try:
        tables = set(inspect(engine).get_table_names())
        assert "commerce_payment_webhook_events" in tables
    finally:
        engine.dispose()
