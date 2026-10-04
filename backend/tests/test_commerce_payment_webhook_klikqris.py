"""COM-009 KlikQRIS MY PG webhook route integration tests.

These tests exercise the actual FastAPI route
``POST /api/v1/commerce/webhooks/klikqris-mypg`` against a
real SQLite session so every wiring layer (parser -> lookup ->
decision -> transition) is verified end-to-end.
"""

import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

import json
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.dialects.postgresql import JSONB, ENUM
from sqlalchemy import JSON

from app.api.v1.commerce_webhooks import KLIKQRIS_MYPG_NOTIFICATION_ROUTE_PATH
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

MYPG_PATH = f"{settings.api_v1_prefix}{KLIKQRIS_MYPG_NOTIFICATION_ROUTE_PATH}"
TEST_MERCHANT_ID = "MERCHANT-UNDER-TEST"
TEST_SIGNATURE = "sig-from-create-response"
REQUEST_TIMESTAMP = "2026-09-23T02:00:00Z"
OTHER_PROVIDER_CODE = "OTHER_FAKE_PROVIDER"

OWNER = AdminUser(
    id=9101,
    username="webhook-owner",
    password_hash="fake",
    role=AdminRole.OWNER,
    is_active=True,
)

_MODELS = (
    AdminUser,
    AuditLog,
    Capability,
    CommerceOrder,
    CommerceOrderItem,
    CommercePayment,
    CommercePaymentWebhookEvent,
    CommercePurchase,
    Customer,
    PlanCapability,
    Product,
    ProductOffer,
    ProductPlan,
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


def _engine(url="sqlite+pysqlite://"):
    eng = create_engine(
        url,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    _portable_metadata().create_all(eng)
    return eng


def _session(eng=None) -> Session:
    return Session(eng if eng is not None else _engine())


def _client(db: Session) -> TestClient:
    def _get_db():
        yield db
    app.dependency_overrides[get_db] = _get_db
    return TestClient(app, raise_server_exceptions=True)


def _teardown() -> None:
    app.dependency_overrides.clear()


def _seed_payment(
    db: Session,
    *,
    provider_code: str = "KLIKQRIS_MYPG_SANDBOX",
    unit_amount: int = 20000,
) -> CommercePayment:
    ref = f"PAY-{_counter[0]}"
    payment = CommercePayment(
        payment_reference=ref,
        order_id=_uid[0],
        request_id=f"req-{_counter[0]}",
        provider_code=provider_code,
        provider_payment_id=ref,
        amount=unit_amount,
        currency="IDR",
        status=CommercePaymentStatus.PENDING,
        payable_amount=unit_amount,
        provider_payload={"signature": TEST_SIGNATURE},
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return payment


_uid = [9200000000]
_counter = [0]


def _webhook_body(
    *,
    order_id: str = "PAY-1",
    amount_request: int = 20000,
    amount_paid: int = 20021,
    status: str = "PAID",
    merchant_id: str = TEST_MERCHANT_ID,
    signature: str = TEST_SIGNATURE,
) -> dict:
    return {
        "status": "success",
        "message": "Payment received successfully",
        "data": {
            "order_id": order_id,
            "amount_request": amount_request,
            "amount_paid": amount_paid,
            "payment_date": REQUEST_TIMESTAMP,
            "status": status,
            "merchant_id": merchant_id,
            "via": "QRIS",
            "signature": signature,
        },
    }


def _post(client: TestClient, payload: dict, *, request_id: str = "evt-1") -> TestClient:
    body = json.dumps(payload, separators=(",", ":"), sort_keys=False).encode("utf-8")
    return client.post(
        MYPG_PATH,
        content=body,
        headers={
            "Content-Type": "application/json",
            "Request-Id": request_id,
            "Request-Timestamp": REQUEST_TIMESTAMP,
        },
    )


@pytest.fixture
def mypg_settings(monkeypatch):
    monkeypatch.setattr(settings, "klikqris_mypg_sandbox_enabled", True)
    monkeypatch.setattr(settings, "klikqris_mypg_merchant_id", TEST_MERCHANT_ID)
    return settings


# ── Integration tests ──────────────────────────────────


def test_valid_webhook_transitions_paid_and_syncs_order(mypg_settings) -> None:
    with _session() as db:
        payment = _seed_payment(db)
        client = _client(db)
        try:
            resp = _post(
                client,
                _webhook_body(
                    order_id=payment.payment_reference,
                    amount_request=payment.amount,
                    amount_paid=payment.payable_amount,
                ),
            )
            assert resp.status_code == 200
            assert resp.json()["status"] == "accepted"
            fresh = db.get(CommercePayment, payment.id)
            assert fresh.status is CommercePaymentStatus.PAID
            assert fresh.paid_at is not None
            rows = db.query(CommercePaymentWebhookEvent).all()
            assert len(rows) == 1
            assert rows[0].outcome is CommercePaymentWebhookOutcome.APPLIED
        finally:
            _teardown()


def test_wrong_amount_request_rejected(mypg_settings) -> None:
    with _session() as db:
        payment = _seed_payment(db)
        client = _client(db)
        try:
            resp = _post(
                client,
                _webhook_body(
                    order_id=payment.payment_reference,
                    amount_request=payment.amount + 1,
                    amount_paid=payment.payable_amount,
                ),
            )
            assert resp.status_code == 400
            fresh = db.get(CommercePayment, payment.id)
            assert fresh.status is CommercePaymentStatus.PENDING
            assert fresh.paid_at is None
        finally:
            _teardown()


def test_wrong_amount_paid_rejected(mypg_settings) -> None:
    with _session() as db:
        payment = _seed_payment(db)
        client = _client(db)
        try:
            resp = _post(
                client,
                _webhook_body(
                    order_id=payment.payment_reference,
                    amount_request=payment.amount,
                    amount_paid=payment.payable_amount + 1,
                ),
            )
            assert resp.status_code == 400
            fresh = db.get(CommercePayment, payment.id)
            assert fresh.status is CommercePaymentStatus.PENDING
        finally:
            _teardown()


def test_wrong_signature_rejected(mypg_settings) -> None:
    with _session() as db:
        payment = _seed_payment(db)
        client = _client(db)
        try:
            resp = _post(
                client,
                _webhook_body(
                    order_id=payment.payment_reference,
                    amount_request=payment.amount,
                    amount_paid=payment.payable_amount,
                    signature="wrong-signature",
                ),
            )
            assert resp.status_code == 401
            fresh = db.get(CommercePayment, payment.id)
            assert fresh.status is CommercePaymentStatus.PENDING
        finally:
            _teardown()


def test_provider_mismatch_rejected(mypg_settings) -> None:
    """Payment with a different provider_code is not found by the lookup
    (provider_code is part of the query), so it returns unknown-reference."""
    with _session() as db:
        payment = _seed_payment(db, provider_code=OTHER_PROVIDER_CODE)
        client = _client(db)
        try:
            resp = _post(
                client,
                _webhook_body(
                    order_id=payment.payment_reference,
                    amount_request=payment.amount,
                    amount_paid=payment.payable_amount,
                ),
            )
            assert resp.status_code == 404
            assert resp.json()["reason"] == "unknown-reference"
            fresh = db.get(CommercePayment, payment.id)
            assert fresh.status is CommercePaymentStatus.PENDING
        finally:
            _teardown()


def test_unknown_order_id_rejected(mypg_settings) -> None:
    with _session() as db:
        client = _client(db)
        try:
            resp = _post(
                client,
                _webhook_body(order_id="PAY-NONEXISTENT"),
            )
            assert resp.status_code == 404
            assert resp.json()["reason"] == "unknown-reference"
        finally:
            _teardown()


def test_duplicate_exact_webhook_idempotent(mypg_settings) -> None:
    with _session() as db:
        payment = _seed_payment(db)
        client = _client(db)
        try:
            payload = _webhook_body(
                order_id=payment.payment_reference,
                amount_request=payment.amount,
                amount_paid=payment.payable_amount,
            )
            first = _post(client, payload, request_id="evt-dup")
            assert first.status_code == 200
            assert first.json()["outcome"] == "paid-transition-applied"
            paid_at = db.get(CommercePayment, payment.id).paid_at

            second = _post(client, payload, request_id="evt-dup")
            assert second.status_code == 200
            assert second.json()["outcome"] == "duplicate-event"
            fresh = db.get(CommercePayment, payment.id)
            assert fresh.status is CommercePaymentStatus.PAID
            assert fresh.paid_at == paid_at
            rows = db.query(CommercePaymentWebhookEvent).all()
            assert len(rows) == 1
            assert rows[0].outcome is CommercePaymentWebhookOutcome.APPLIED
        finally:
            _teardown()


def test_unknown_status_rejected(mypg_settings) -> None:
    with _session() as db:
        payment = _seed_payment(db)
        client = _client(db)
        try:
            resp = _post(
                client,
                _webhook_body(
                    order_id=payment.payment_reference,
                    status="BOGUS",
                ),
            )
            assert resp.status_code == 400
            fresh = db.get(CommercePayment, payment.id)
            assert fresh.status is CommercePaymentStatus.PENDING
        finally:
            _teardown()


def test_mypg_expired_transitions_pending_to_expired(mypg_settings) -> None:
    with _session() as db:
        payment = _seed_payment(db)
        client = _client(db)
        try:
            resp = _post(
                client,
                _webhook_body(
                    order_id=payment.payment_reference,
                    status="EXPIRED",
                    amount_request=payment.amount,
                    amount_paid=payment.payable_amount,
                    signature=TEST_SIGNATURE,
                ),
            )
            assert resp.status_code == 200
            fresh = db.get(CommercePayment, payment.id)
            assert fresh.status is CommercePaymentStatus.EXPIRED
            rows = db.query(CommercePaymentWebhookEvent).all()
            assert len(rows) == 1
            assert rows[0].outcome is CommercePaymentWebhookOutcome.APPLIED
        finally:
            _teardown()


def test_duplicate_expired_idempotent(mypg_settings) -> None:
    with _session() as db:
        payment = _seed_payment(db)
        client = _client(db)
        try:
            payload = _webhook_body(
                order_id=payment.payment_reference,
                status="EXPIRED",
                amount_request=payment.amount,
                amount_paid=payment.payable_amount,
                signature=TEST_SIGNATURE,
            )
            _post(client, payload, request_id="evt-exp-1")
            second = _post(client, payload, request_id="evt-exp-1")
            assert second.status_code == 200
            assert second.json()["outcome"] == "duplicate-event"
            fresh = db.get(CommercePayment, payment.id)
            assert fresh.status is CommercePaymentStatus.EXPIRED
            rows = db.query(CommercePaymentWebhookEvent).all()
            assert len(rows) == 1
        finally:
            _teardown()


def test_expired_after_paid_does_not_downgrade(mypg_settings) -> None:
    with _session() as db:
        payment = _seed_payment(db)
        client = _client(db)
        try:
            paid = _post(
                client,
                _webhook_body(
                    order_id=payment.payment_reference,
                    status="PAID",
                    amount_request=payment.amount,
                    amount_paid=payment.payable_amount,
                    signature=TEST_SIGNATURE,
                ),
            )
            assert paid.status_code == 200
            assert db.get(CommercePayment, payment.id).status is CommercePaymentStatus.PAID

            expired = _post(
                client,
                _webhook_body(
                    order_id=payment.payment_reference,
                    status="EXPIRED",
                    amount_request=payment.amount,
                    amount_paid=payment.payable_amount,
                    signature=TEST_SIGNATURE,
                ),
            )
            assert expired.status_code == 200
            assert expired.json()["outcome"] == "no-transition-needed"
            fresh = db.get(CommercePayment, payment.id)
            assert fresh.status is CommercePaymentStatus.PAID
        finally:
            _teardown()


def test_paid_after_terminal_expired_does_not_resurrect(mypg_settings) -> None:
    with _session() as db:
        payment = _seed_payment(db)
        client = _client(db)
        try:
            _post(
                client,
                _webhook_body(
                    order_id=payment.payment_reference,
                    status="EXPIRED",
                    amount_request=payment.amount,
                    amount_paid=payment.payable_amount,
                    signature=TEST_SIGNATURE,
                ),
            )
            fresh = db.get(CommercePayment, payment.id)
            assert fresh.status is CommercePaymentStatus.EXPIRED

            paid = _post(
                client,
                _webhook_body(
                    order_id=payment.payment_reference,
                    status="PAID",
                    amount_request=payment.amount,
                    amount_paid=payment.payable_amount,
                    signature=TEST_SIGNATURE,
                ),
            )
            assert paid.status_code == 200
            assert paid.json()["outcome"] == "recorded-no-transition"
            fresh = db.get(CommercePayment, payment.id)
            assert fresh.status is CommercePaymentStatus.EXPIRED
        finally:
            _teardown()


def test_missing_payable_amount_rejected(mypg_settings) -> None:
    """Fail-closed: MY PG transaction without payable_amount is rejected."""
    with _session() as db:
        payment = _seed_payment(db)
        payment.payable_amount = None
        db.commit()
        client = _client(db)
        try:
            resp = _post(
                client,
                _webhook_body(
                    order_id=payment.payment_reference,
                    amount_request=payment.amount,
                    amount_paid=20021,
                ),
            )
            assert resp.status_code == 404
            fresh = db.get(CommercePayment, payment.id)
            assert fresh.status is CommercePaymentStatus.PENDING
        finally:
            _teardown()