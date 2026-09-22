import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

import pytest

from app.services.commerce_payment_providers import PaymentProviderRequest
from app.services.klikqris_sandbox_adapter import (
    KLIKQRIS_PROVIDER_CODE,
    KLIKQRIS_SANDBOX_BASE_URL,
    KlikQRISAdapterConfig,
    KlikQRISAdapterError,
    KlikQRISConfigError,
    KlikQRISResponseError,
    KlikQRISSandboxAdapter,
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
        "base_url": KLIKQRIS_SANDBOX_BASE_URL,
        "merchant_id": "merchant-under-test",
        "api_key": "sandbox-key-under-test",
        "timeout_seconds": 10.0,
        "sandbox_mode": True,
    }
    base.update(overrides)
    return KlikQRISAdapterConfig(**base)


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
            "order_id": "ORD-TEST-1",
            "amount": 15000,
            "total_amount": 15042,
            "qr_string": "QR-UNDER-TEST",
        }
    )
    adapter = KlikQRISSandboxAdapter(make_config(), transport)
    created = adapter.create(make_request())
    assert created.canonical_status == "PENDING"
    assert created.requested_amount == 15000
    assert created.payable_amount == 15042
    assert created.provider_payment_id == "ORD-TEST-1"
    sent = transport.posts[0]
    assert sent["url"] == f"{KLIKQRIS_SANDBOX_BASE_URL}/qris/create"
    assert sent["payload"]["order_id"] == "ORD-TEST-1"
    assert sent["payload"]["amount"] == 15000


def test_provider_boundary_request_payment_returns_pending() -> None:
    transport = FakeTransport(
        post_response={"status": "pending", "order_id": "ORD-TEST-1", "total_amount": 15123}
    )
    adapter = KlikQRISSandboxAdapter(make_config(), transport)
    assert adapter.provider_code == KLIKQRIS_PROVIDER_CODE
    result = adapter.request_payment(make_request())
    assert result.status == "PENDING"
    assert result.provider_payment_id == "ORD-TEST-1"


def test_status_success_maps_to_paid_only_from_provider_evidence() -> None:
    transport = FakeTransport(
        get_response={"status": "SUCCESS", "order_id": "ORD-TEST-1", "total_amount": 15042}
    )
    adapter = KlikQRISSandboxAdapter(make_config(), transport)
    status = adapter.check_status("ORD-TEST-1")
    assert status.raw_status == "SUCCESS"
    assert status.canonical_status == "PAID"
    assert status.payable_amount == 15042
    assert transport.gets[0]["url"].endswith("/qris/status/ORD-TEST-1")


def test_status_expired_and_pending_mapping() -> None:
    adapter = KlikQRISSandboxAdapter(
        make_config(), FakeTransport(get_response={"status": "EXPIRED", "order_id": "ORD-X"})
    )
    assert adapter.check_status("ORD-X").canonical_status == "EXPIRED"
    assert canonical_status("pending") == "PENDING"
    assert canonical_status("success") == "PAID"
    assert canonical_status("expired") == "EXPIRED"


def test_unknown_and_malformed_fail_closed() -> None:
    adapter = KlikQRISSandboxAdapter(
        make_config(), FakeTransport(get_response={"status": "BOGUS", "order_id": "ORD-X"})
    )
    with pytest.raises(KlikQRISResponseError):
        adapter.check_status("ORD-X")

    malformed = KlikQRISSandboxAdapter(
        make_config(), FakeTransport(get_response={"unexpected": 1})
    )
    with pytest.raises(KlikQRISResponseError):
        malformed.check_status("ORD-X")

    wrong_order = KlikQRISSandboxAdapter(
        make_config(),
        FakeTransport(get_response={"status": "SUCCESS", "order_id": "ORD-OTHER"}),
    )
    with pytest.raises(KlikQRISResponseError):
        wrong_order.check_status("ORD-X")


def test_missing_credential_and_bad_base_url_fail_closed() -> None:
    with pytest.raises(KlikQRISConfigError):
        KlikQRISSandboxAdapter(make_config(merchant_id=""), FakeTransport()).create(
            make_request()
        )
    with pytest.raises(KlikQRISConfigError):
        KlikQRISSandboxAdapter(make_config(api_key=""), FakeTransport()).create(
            make_request()
        )
    with pytest.raises(KlikQRISConfigError):
        KlikQRISSandboxAdapter(
            make_config(base_url="https://klikqris.com/api"), FakeTransport()
        )
    with pytest.raises(KlikQRISConfigError):
        KlikQRISSandboxAdapter(make_config(sandbox_mode=False), FakeTransport())


def test_timeout_network_and_server_side_amount_validation() -> None:
    broken = KlikQRISSandboxAdapter(
        make_config(), FakeTransport(error=TimeoutError("slow"))
    )
    with pytest.raises(KlikQRISAdapterError):
        broken.create(make_request())

    adapter = KlikQRISSandboxAdapter(
        make_config(),
        FakeTransport(post_response={"status": "PENDING", "order_id": "ORD-TEST-1"}),
    )
    with pytest.raises(KlikQRISResponseError):
        adapter.create(make_request(amount=0))
    with pytest.raises(KlikQRISResponseError):
        adapter.create(make_request(currency="USD"))
    with pytest.raises(KlikQRISResponseError):
        adapter.create(make_request(order_reference="  "))


def test_documented_total_amount_is_not_fraud_and_identity_checked() -> None:
    transport = FakeTransport(
        post_response={
            "status": "PENDING",
            "order_id": "ORD-TEST-1",
            "amount": 15000,
            "total_amount": 15999,
        }
    )
    adapter = KlikQRISSandboxAdapter(make_config(), transport)
    created = adapter.create(make_request(amount=15000))
    assert created.requested_amount == 15000
    assert created.payable_amount == 15999

    mismatch = KlikQRISSandboxAdapter(
        make_config(),
        FakeTransport(
            post_response={
                "status": "PENDING",
                "order_id": "ORD-DIFFERENT",
                "total_amount": 15042,
            }
        ),
    )
    with pytest.raises(KlikQRISResponseError):
        mismatch.create(make_request())


def test_real_sandbox_contract_regressions() -> None:
    enveloped = FakeTransport(
        post_response={
            "status": True,
            "message": "Transaction Created Successfully",
            "data": {
                "status": "PENDING",
                "order_id": "ORD-TEST-1",
                "amount": "15000.00",
                "amount_uniq": "669.00",
                "total_amount": "15669.00",
                "signature": "sig-under-test",
            },
        }
    )
    adapter = KlikQRISSandboxAdapter(make_config(), enveloped)
    created = adapter.create(make_request())
    assert created.canonical_status == "PENDING"
    assert created.requested_amount == 15000
    assert created.payable_amount == 15669
    assert created.provider_payment_id == "ORD-TEST-1"
    sent = enveloped.posts[0]
    assert set(sent["payload"].keys()) == {"order_id", "amount"}

    enveloped_status = FakeTransport(
        get_response={
            "status": True,
            "message": "Transaction detail retrieved",
            "data": {"status": "PENDING", "order_id": "ORD-TEST-1", "total_amount": "15669.00"},
        }
    )
    checked = KlikQRISSandboxAdapter(make_config(), enveloped_status).check_status("ORD-TEST-1")
    assert checked.canonical_status == "PENDING"
    assert checked.payable_amount == 15669


def test_secret_redaction_and_no_forged_paid() -> None:
    transport = FakeTransport(
        post_response={"status": "PENDING", "order_id": "ORD-TEST-1"}
    )
    adapter = KlikQRISSandboxAdapter(make_config(), transport)
    summary = adapter.safe_config_summary()
    assert "sandbox-key-under-test" not in str(summary)
    assert summary["sandbox_mode"] is True
    failure = adapter.describe_failure("create", KlikQRISResponseError("x"))
    assert "sandbox-key-under-test" not in str(failure)

    forged = KlikQRISSandboxAdapter(
        make_config(),
        FakeTransport(post_response={"status": "SUCCESS", "order_id": "ORD-TEST-1"}),
    )
    with pytest.raises(KlikQRISResponseError):
        forged.create(make_request())
