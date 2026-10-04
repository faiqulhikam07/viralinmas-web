import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

import pytest

from app.services.commerce_payment_providers import PaymentProviderRequest
from app.services.klikqris_mypg_sandbox_adapter import (
    KLIKQRIS_MYPG_PROVIDER_CODE,
    KLIKQRIS_MYPG_SANDBOX_BASE_URL,
    KlikQRISMyPGAdapterConfig,
    KlikQRISMyPGAdapterError,
    KlikQRISMyPGConfigError,
    KlikQRISMyPGResponseError,
    KlikQRISMyPGSandboxAdapter,
    canonical_status,
)


def make_request(**overrides) -> PaymentProviderRequest:
    base = {
        "payment_reference": "PAY-TEST-1",
        "order_reference": "ORD-TEST-1",
        "amount": 15000,
        "currency": "IDR",
        "request_id": "req-test-1",
        "expires_at": None,
    }
    base.update(overrides)
    return PaymentProviderRequest(**base)


def make_config(**overrides):
    base = {
        "base_url": KLIKQRIS_MYPG_SANDBOX_BASE_URL,
        "merchant_id": "merchant-under-test",
        "api_key": "sandbox-key-under-test",
        "timeout_seconds": 10.0,
        "sandbox_mode": True,
    }
    base.update(overrides)
    return KlikQRISMyPGAdapterConfig(**base)


class FakeTransport:
    def __init__(self, *, post_response=None, get_response=None, error=None):
        self.post_response = post_response
        self.get_response = get_response
        self.error = error
        self.posts = []
        self.gets = []

    def post(self, url, *, headers, payload, timeout_seconds):
        self.posts.append(
            {"url": url, "payload": dict(payload), "timeout_seconds": timeout_seconds}
        )
        self.last_headers = dict(headers)
        if self.error is not None:
            raise self.error
        assert isinstance(self.post_response, dict)
        return dict(self.post_response)

    def get(self, url, *, headers, timeout_seconds):
        self.gets.append({"url": url, "timeout_seconds": timeout_seconds})
        self.last_headers = dict(headers)
        if self.error is not None:
            raise self.error
        assert isinstance(self.get_response, dict)
        return dict(self.get_response)


def test_create_happy_path_pending_with_unique_code_total() -> None:
    transport = FakeTransport(
        post_response={
            "status": "PENDING",
            "order_id": "PAY-TEST-1",
            "amount": 15000,
            "total_amount": 15042,
            "direct_url": "https://klikqris.com/pay/PAY-TEST-1",
            "qris_url": "QR-UNDER-TEST",
            "signature": "sig-under-test",
        }
    )
    adapter = KlikQRISMyPGSandboxAdapter(make_config(), transport)
    created = adapter.create(make_request())
    assert created.canonical_status == "PENDING"
    assert created.requested_amount == 15000
    assert created.payable_amount == 15042
    assert created.provider_payment_id == "PAY-TEST-1"
    assert created.checkout_url == "https://klikqris.com/pay/PAY-TEST-1"
    assert created.qr_payload == "QR-UNDER-TEST"
    assert created.signature == "sig-under-test"
    sent = transport.posts[0]
    assert sent["url"] == f"{KLIKQRIS_MYPG_SANDBOX_BASE_URL}/qrisv2/create"
    assert sent["payload"]["order_id"] == "PAY-TEST-1"
    assert sent["payload"]["amount"] == 15000
    assert sent["payload"]["id_merchant"] == "merchant-under-test"


def test_provider_boundary_request_payment_returns_pending() -> None:
    transport = FakeTransport(
        post_response={
            "status": "pending",
            "order_id": "PAY-TEST-1",
            "total_amount": 15123,
            "signature": "sig-under-test",
            "qris_url": "QR-UNDER-TEST",
        }
    )
    adapter = KlikQRISMyPGSandboxAdapter(make_config(), transport)
    assert adapter.provider_code == KLIKQRIS_MYPG_PROVIDER_CODE
    result = adapter.request_payment(make_request())
    assert result.status == "PENDING"
    assert result.provider_payment_id == "PAY-TEST-1"
    assert result.signature == "sig-under-test"
    assert result.payable_amount == 15123


def test_request_payment_persists_payable_amount_through_prepare() -> None:
    """End-to-end regression: adapter -> request_payment -> prepare_payment -> persisted.

    Verifies that payable_amount propagates through the full provider
    abstraction and survives persistence, catching the DTO gap where
    ProviderPaymentResult previously lacked the field.
    """
    from hashlib import sha256
    from sqlalchemy import JSON, MetaData, create_engine
    from sqlalchemy.dialects.postgresql import JSONB, ENUM
    from sqlalchemy.orm import Session
    from sqlalchemy.pool import StaticPool

    from app.models.base import Base
    from app.models import (
        AdminUser,
        AuditLog,
        CommerceOrder,
        CommerceOrderStatus,
        CommercePayment,
        CommercePaymentStatus,
        Customer,
    )
    from app.services import commerce_payment_service as payment_service

    metadata = MetaData()
    for model in (
        AdminUser,
        AuditLog,
        CommerceOrder,
        CommercePayment,
        Customer,
    ):
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
            if isinstance(column.type, ENUM):
                column.type = column.type.as_generic()

    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata.create_all(engine)

    request_id = "e2e-request-1"
    payment_reference = f"PAY-{sha256(request_id.encode('utf-8')).hexdigest().upper()[:20]}"

    transport = FakeTransport(
        post_response={
            "status": "PENDING",
            "order_id": payment_reference,
            "amount": 30000,
            "total_amount": 30021,
            "signature": "synthetic-test-signature-endtoend",
            "qris_url": "qris://sandbox/endtoend",
        }
    )
    adapter = KlikQRISMyPGSandboxAdapter(make_config(), transport)

    with Session(engine) as db:
        admin = AdminUser(id=1, username="test-admin", password_hash="x", role="OWNER", is_active=True)
        db.add(admin)
        customer = Customer(telegram_user_id=9990001, telegram_username="e2e-user", is_active=True)
        db.add(customer)
        db.flush()
        order = CommerceOrder(
            order_reference="ORD-ENDTOEND-1",
            customer_id=customer.id,
            request_id="req-endtoend-1",
            subtotal_amount=30000,
            total_amount=30000,
            currency="IDR",
            status=CommerceOrderStatus.AWAITING_PAYMENT,
        )
        db.add(order)
        db.flush()

        payment, replayed = payment_service.prepare_payment(
            db=db,
            owner=admin,
            order=order,
            request_id=request_id,
            provider_code="KLIKQRIS_MYPG_SANDBOX",
            provider=adapter,
            commit=True,
        )

        assert payment.amount == 30000
        assert payment.payable_amount == 30021
        assert payment.provider_payment_id == payment_reference
        assert payment.status == CommercePaymentStatus.PENDING
        assert payment.provider_payload is not None
        assert "synthetic-test-signature-endtoend" in str(payment.provider_payload)

        fresh = db.get(CommercePayment, payment.id)
        assert fresh.payable_amount == 30021


def test_status_success_maps_to_paid_only_from_provider_evidence() -> None:
    transport = FakeTransport(
        get_response={
            "status": "SUCCESS",
            "order_id": "PAY-TEST-1",
            "total_amount": 15042,
        }
    )
    adapter = KlikQRISMyPGSandboxAdapter(make_config(), transport)
    status = adapter.check_status("PAY-TEST-1")
    assert status.raw_status == "SUCCESS"
    assert status.canonical_status == "PAID"
    assert status.payable_amount == 15042
    url = transport.gets[0]["url"]
    assert "/qrisv2/status/" in url
    assert "merchant-under-test" in url
    assert "PAY-TEST-1" in url


def test_status_url_includes_merchant_id_and_order_id() -> None:
    adapter = KlikQRISMyPGSandboxAdapter(make_config(), FakeTransport())
    try:
        adapter.check_status("PAY-TEST-1")
    except Exception:
        pass
    url = adapter._transport.gets[0]["url"]
    assert "merchant-under-test" in url
    assert "PAY-TEST-1" in url
    assert url.startswith(KLIKQRIS_MYPG_SANDBOX_BASE_URL)


def test_status_expired_and_pending_mapping() -> None:
    adapter = KlikQRISMyPGSandboxAdapter(
        make_config(), FakeTransport(get_response={"status": "EXPIRED", "order_id": "PAY-X"})
    )
    assert adapter.check_status("PAY-X").canonical_status == "EXPIRED"
    assert canonical_status("pending") == "PENDING"
    assert canonical_status("success") == "PAID"
    assert canonical_status("expired") == "EXPIRED"


def test_unknown_and_malformed_fail_closed() -> None:
    adapter = KlikQRISMyPGSandboxAdapter(
        make_config(), FakeTransport(get_response={"status": "BOGUS", "order_id": "PAY-X"})
    )
    with pytest.raises(KlikQRISMyPGResponseError):
        adapter.check_status("PAY-X")

    malformed = KlikQRISMyPGSandboxAdapter(
        make_config(), FakeTransport(get_response={"unexpected": 1})
    )
    with pytest.raises(KlikQRISMyPGResponseError):
        malformed.check_status("PAY-X")

    wrong_order = KlikQRISMyPGSandboxAdapter(
        make_config(),
        FakeTransport(get_response={"status": "SUCCESS", "order_id": "PAY-OTHER"}),
    )
    with pytest.raises(KlikQRISMyPGResponseError):
        wrong_order.check_status("PAY-X")


def test_missing_credential_and_bad_base_url_fail_closed() -> None:
    with pytest.raises(KlikQRISMyPGConfigError):
        KlikQRISMyPGSandboxAdapter(make_config(merchant_id=""), FakeTransport()).create(
            make_request()
        )
    with pytest.raises(KlikQRISMyPGConfigError):
        KlikQRISMyPGSandboxAdapter(make_config(api_key=""), FakeTransport()).create(
            make_request()
        )
    with pytest.raises(KlikQRISMyPGConfigError):
        KlikQRISMyPGSandboxAdapter(
            make_config(base_url="https://klikqris.com/api"), FakeTransport()
        )
    with pytest.raises(KlikQRISMyPGConfigError):
        KlikQRISMyPGSandboxAdapter(make_config(sandbox_mode=False), FakeTransport())


def test_timeout_network_and_server_side_amount_validation() -> None:
    broken = KlikQRISMyPGSandboxAdapter(
        make_config(), FakeTransport(error=TimeoutError("slow"))
    )
    with pytest.raises(KlikQRISMyPGAdapterError):
        broken.create(make_request())

    adapter = KlikQRISMyPGSandboxAdapter(
        make_config(),
        FakeTransport(post_response={"status": "PENDING", "order_id": "ORD-TEST-1"}),
    )
    with pytest.raises(KlikQRISMyPGResponseError):
        adapter.create(make_request(amount=0))
    with pytest.raises(KlikQRISMyPGResponseError):
        adapter.create(make_request(currency="USD"))
    with pytest.raises(KlikQRISMyPGResponseError):
        adapter.create(make_request(order_reference="  "))


def test_documented_total_amount_is_not_fraud_and_identity_checked() -> None:
    transport = FakeTransport(
        post_response={
            "status": "PENDING",
            "order_id": "PAY-TEST-1",
            "amount": 15000,
            "total_amount": 15999,
            "signature": "sig-under-test",
            "qris_url": "QR-UNDER-TEST",
        }
    )
    adapter = KlikQRISMyPGSandboxAdapter(make_config(), transport)
    created = adapter.create(make_request(amount=15000))
    assert created.requested_amount == 15000
    assert created.payable_amount == 15999

    mismatch = KlikQRISMyPGSandboxAdapter(
        make_config(),
        FakeTransport(
            post_response={
                "status": "PENDING",
                "order_id": "PAY-DIFFERENT",
                "total_amount": 15042,
                "signature": "sig-under-test",
                "qris_url": "QR-UNDER-TEST",
            }
        ),
    )
    with pytest.raises(KlikQRISMyPGResponseError):
        mismatch.create(make_request())


def test_real_sandbox_contract_regressions() -> None:
    enveloped = FakeTransport(
        post_response={
            "status": True,
            "message": "Transaction Created Successfully",
            "data": {
                "status": "PENDING",
                "order_id": "PAY-TEST-1",
                "amount": "15000.00",
                "amount_uniq": "669.00",
                "total_amount": "15669.00",
                "signature": "sig-under-test",
                "direct_url": "https://klikqris.com/pay/PAY-TEST-1",
                "qris_url": "QR-UNDER-TEST",
            },
        }
    )
    adapter = KlikQRISMyPGSandboxAdapter(make_config(), enveloped)
    created = adapter.create(make_request())
    assert created.canonical_status == "PENDING"
    assert created.requested_amount == 15000
    assert created.payable_amount == 15669
    assert created.provider_payment_id == "PAY-TEST-1"
    assert created.checkout_url == "https://klikqris.com/pay/PAY-TEST-1"
    assert created.qr_payload == "QR-UNDER-TEST"
    assert created.signature == "sig-under-test"
    sent = enveloped.posts[0]
    assert set(sent["payload"].keys()) == {"order_id", "id_merchant", "amount"}

    enveloped_status = FakeTransport(
        get_response={
            "status": True,
            "message": "Transaction detail retrieved",
            "data": {"status": "PENDING", "order_id": "PAY-TEST-1", "total_amount": "15669.00"},
        }
    )
    checked = KlikQRISMyPGSandboxAdapter(make_config(), enveloped_status).check_status("PAY-TEST-1")
    assert checked.canonical_status == "PENDING"
    assert checked.payable_amount == 15669


def test_create_uses_payment_reference_as_order_id() -> None:
    """FIX: adapter must send payment_reference as KlikQRIS order_id,
    never the internal order_reference."""
    transport = FakeTransport(
        post_response={
            "status": "PENDING",
            "order_id": "PAY-ABC",
            "amount": 30000,
            "total_amount": 30021,
            "signature": "sig-under-test",
            "qris_url": "QR-UNDER-TEST",
        }
    )
    adapter = KlikQRISMyPGSandboxAdapter(make_config(), transport)
    created = adapter.create(
        make_request(payment_reference="PAY-ABC", order_reference="ORD-XYZ")
    )
    assert created.provider_payment_id == "PAY-ABC"
    assert created.signature == "sig-under-test"
    sent = transport.posts[0]
    assert sent["payload"]["order_id"] == "PAY-ABC"
    assert sent["payload"]["order_id"] != "ORD-XYZ"


def test_secret_redaction_and_no_forged_paid() -> None:
    """FIX: adapter must send payment_reference as KlikQRIS order_id,
    never the internal order_reference."""
    transport = FakeTransport(
        post_response={
            "status": "PENDING",
            "order_id": "PAY-ABC",
            "amount": 30000,
            "total_amount": 30021,
            "signature": "sig-under-test",
            "qris_url": "QR-UNDER-TEST",
        }
    )
    adapter = KlikQRISMyPGSandboxAdapter(make_config(), transport)
    created = adapter.create(
        make_request(payment_reference="PAY-ABC", order_reference="ORD-XYZ")
    )
    assert created.provider_payment_id == "PAY-ABC"
    assert created.signature == "sig-under-test"
    sent = transport.posts[0]
    assert sent["payload"]["order_id"] == "PAY-ABC"
    assert sent["payload"]["order_id"] != "ORD-XYZ"
    transport = FakeTransport(
        post_response={"status": "PENDING", "order_id": "ORD-TEST-1"}
    )
    adapter = KlikQRISMyPGSandboxAdapter(make_config(), transport)
    summary = adapter.safe_config_summary()
    assert "sandbox-key-under-test" not in str(summary)
    assert summary["sandbox_mode"] is True
    failure = adapter.describe_failure("create", KlikQRISMyPGResponseError("x"))
    assert "sandbox-key-under-test" not in str(failure)

    forged = KlikQRISMyPGSandboxAdapter(
        make_config(),
        FakeTransport(post_response={"status": "SUCCESS", "order_id": "ORD-TEST-1"}),
    )
    with pytest.raises(KlikQRISMyPGResponseError):
        forged.create(make_request())


def test_mypg_sandbox_host_allowlist() -> None:
    adapter = KlikQRISMyPGSandboxAdapter(make_config(), FakeTransport())
    url = adapter._config.base_url
    from urllib.parse import urlsplit
    parsed = urlsplit(url)
    assert parsed.hostname in {"klikqris.com"}
    assert parsed.scheme == "https"


def test_status_url_uses_exact_contract() -> None:
    adapter = KlikQRISMyPGSandboxAdapter(make_config(), FakeTransport())
    try:
        adapter.check_status("ORD-TEST-1")
    except Exception:
        pass
    url = adapter._transport.gets[0]["url"]
    assert url == (
        f"{KLIKQRIS_MYPG_SANDBOX_BASE_URL}"
        f"/qrisv2/status/merchant-under-test/ORD-TEST-1"
    )


def test_unsafe_order_id_is_url_encoded() -> None:
    from urllib.parse import quote, urlsplit

    unsafe_id = "PAY/TEST\\XX"
    transport = FakeTransport(
        get_response={"status": "PENDING", "order_id": unsafe_id}
    )
    adapter = KlikQRISMyPGSandboxAdapter(make_config(), transport)
    status = adapter.check_status(unsafe_id)
    url = transport.gets[0]["url"]
    encoded = quote(unsafe_id, safe="")
    assert encoded in url
    assert status.canonical_status == "PENDING"


def test_headers_in_status_request() -> None:
    adapter = KlikQRISMyPGSandboxAdapter(make_config(), FakeTransport())
    try:
        adapter.check_status("ORD-TEST-1")
    except Exception:
        pass
    headers = adapter._transport.gets[0].get("headers", adapter._transport.last_headers)
    assert headers.get("x-api-key") == "sandbox-key-under-test"
    assert headers.get("id_merchant") == "merchant-under-test"


def test_status_response_identity_mismatch() -> None:
    transport = FakeTransport(
        get_response={
            "status": "SUCCESS",
            "order_id": "PAY-OTHER",
            "total_amount": 15042,
        }
    )
    adapter = KlikQRISMyPGSandboxAdapter(make_config(), transport)
    with pytest.raises(KlikQRISMyPGResponseError):
        adapter.check_status("PAY-TEST-1")


def test_total_amount_preserved_in_status() -> None:
    transport = FakeTransport(
        get_response={
            "status": "PAID",
            "order_id": "PAY-TEST-1",
            "total_amount": 15999,
        }
    )
    adapter = KlikQRISMyPGSandboxAdapter(make_config(), transport)
    status = adapter.check_status("PAY-TEST-1")
    assert status.payable_amount == 15999