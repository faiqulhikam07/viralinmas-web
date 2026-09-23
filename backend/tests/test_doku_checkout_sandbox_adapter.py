import json
import os
from datetime import datetime, timezone

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.services.commerce_payment_providers import PaymentProviderRequest
from app.services.doku_checkout_sandbox_adapter import (
    DOKU_CHECKOUT_SANDBOX_HOSTS,
    DOKU_CREATE_PATH,
    DOKU_PROVIDER_CODE,
    DOKU_SANDBOX_BASE_URL,
    DOKUAdapterConfig,
    DOKUCheckoutSandboxAdapter,
    DOKUConfigError,
    DOKUResponseError,
    DOKUTransportError,
    build_digest,
    build_signature_component,
    canonical_status,
    sign_component,
)


FIXED_NOW = datetime(2026, 9, 22, 1, 2, 3, tzinfo=timezone.utc)


def make_config(**overrides) -> DOKUAdapterConfig:
    values = {
        "base_url": DOKU_SANDBOX_BASE_URL,
        "client_id": "MCH-TEST-CLIENT",
        "secret_key": SecretStr("sandbox-secret-under-test"),
        "timeout_seconds": 8.0,
        "payment_due_date_minutes": 60,
        "sandbox_mode": True,
    }
    values.update(overrides)
    return DOKUAdapterConfig(**values)


def make_request(**overrides) -> PaymentProviderRequest:
    values = {
        "payment_reference": "PAY-ABC123",
        "order_reference": "ORD-ABC123",
        "amount": 125_000,
        "currency": "IDR",
        "request_id": "request-under-test",
        "expires_at": None,
    }
    values.update(overrides)
    return PaymentProviderRequest(**values)


def create_response(**overrides):
    response = {
        "message": ["SUCCESS"],
        "response": {
            "order": {
                "amount": "125000",
                "invoice_number": "PAY-ABC123",
                "currency": "IDR",
            },
            "payment": {
                "payment_due_date": 60,
                "token_id": "sandbox-token-under-test",
                "url": "https://sandbox.doku.com/checkout-link-v2/sandbox-token-under-test",
                "expired_date": "20260922020203",
            },
        },
    }
    response["response"].update(overrides)
    return response


class FakeTransport:
    def __init__(self, *, post_response=None, get_response=None, error=None):
        self.post_response = post_response
        self.get_response = get_response
        self.error = error
        self.posts = []
        self.gets = []

    def post(self, url, *, headers, body, timeout_seconds):
        self.posts.append(
            {
                "url": url,
                "headers": dict(headers),
                "body": body,
                "timeout_seconds": timeout_seconds,
            }
        )
        if self.error:
            raise self.error
        return self.post_response

    def get(self, url, *, headers, timeout_seconds):
        self.gets.append(
            {
                "url": url,
                "headers": dict(headers),
                "timeout_seconds": timeout_seconds,
            }
        )
        if self.error:
            raise self.error
        return self.get_response


def make_adapter(transport, config=None):
    return DOKUCheckoutSandboxAdapter(
        config or make_config(),
        transport,
        now_factory=lambda: FIXED_NOW,
        request_id_factory=lambda: "status-request-under-test",
    )


def status_response(
    status="PENDING", *, invoice="PAY-ABC123", amount=125_000, currency="IDR"
):
    return {
        "service": {"id": "QRIS"},
        "channel": {"id": "QRIS"},
        "transaction": {"status": status, "original_request_id": "doku-request"},
        "order": {"invoice_number": invoice, "amount": amount, "currency": currency},
    }


def test_missing_disabled_or_non_sandbox_config_fails_closed() -> None:
    settings = Settings(
        _env_file=None,
        database_url="sqlite+pysqlite:///:memory:",
        doku_sandbox_enabled=False,
    )
    with pytest.raises(DOKUConfigError):
        DOKUCheckoutSandboxAdapter.from_settings(settings, FakeTransport())
    with pytest.raises(DOKUConfigError):
        DOKUCheckoutSandboxAdapter(make_config(client_id=""), FakeTransport())
    with pytest.raises(DOKUConfigError):
        DOKUCheckoutSandboxAdapter(make_config(secret_key=None), FakeTransport())
    with pytest.raises(DOKUConfigError):
        DOKUCheckoutSandboxAdapter(
            make_config(base_url="https://api.doku.com"), FakeTransport()
        )
    with pytest.raises(DOKUConfigError):
        DOKUCheckoutSandboxAdapter(make_config(sandbox_mode=False), FakeTransport())


def test_official_signature_component_and_get_omits_digest() -> None:
    official = build_signature_component(
        client_id="MCH-0001-10791114622547",
        request_id="cc682442-6c22-493e-8121-b9ef6b3fa728",
        request_timestamp="2020-08-11T08:45:42Z",
        request_target="/doku-virtual-account/v2/payment-code",
        digest="5WIYK2TJg6iiZ0d5v4IXSR0EkYEkYOezJIma3Ufli5s=",
    )
    assert official == (
        "Client-Id:MCH-0001-10791114622547\n"
        "Request-Id:cc682442-6c22-493e-8121-b9ef6b3fa728\n"
        "Request-Timestamp:2020-08-11T08:45:42Z\n"
        "Request-Target:/doku-virtual-account/v2/payment-code\n"
        "Digest:5WIYK2TJg6iiZ0d5v4IXSR0EkYEkYOezJIma3Ufli5s="
    )
    assert "Digest:" not in build_signature_component(
        client_id="client", request_id="request", request_timestamp="timestamp",
        request_target="/orders/v1/status/INV-1"
    )


def test_digest_and_signature_are_exact_and_body_bytes_are_transmitted() -> None:
    transport = FakeTransport(post_response=create_response())
    adapter = make_adapter(transport)
    adapter.create(make_request())
    sent = transport.posts[0]
    body = sent["body"]
    payload = json.loads(body)
    assert payload == {
        "order": {"amount": 125_000, "invoice_number": "PAY-ABC123", "currency": "IDR"},
        "payment": {"payment_due_date": 60},
    }
    component = build_signature_component(
        client_id=sent["headers"]["Client-Id"],
        request_id=sent["headers"]["Request-Id"],
        request_timestamp=sent["headers"]["Request-Timestamp"],
        request_target=DOKU_CREATE_PATH,
        digest=build_digest(body),
    )
    assert sent["headers"]["Signature"] == sign_component(
        component, "sandbox-secret-under-test"
    )
    assert sent["headers"]["Request-Timestamp"] == "2026-09-22T01:02:03Z"


def test_create_happy_path_uses_server_values_and_returns_pending() -> None:
    transport = FakeTransport(post_response=create_response())
    adapter = make_adapter(transport)
    created = adapter.create(make_request())
    assert adapter.provider_code == DOKU_PROVIDER_CODE
    assert created.provider_payment_id == "PAY-ABC123"
    assert created.canonical_status == "PENDING"
    assert created.payment_url.startswith("https://sandbox.doku.com/")
    assert transport.posts[0]["url"] == f"{DOKU_SANDBOX_BASE_URL}{DOKU_CREATE_PATH}"
    neutral = adapter.request_payment(make_request())
    assert neutral.status == "PENDING"
    assert neutral.provider_payment_id == "PAY-ABC123"
    assert transport.posts[0]["headers"]["Request-Id"] == transport.posts[1]["headers"][
        "Request-Id"
    ]
    assert len(transport.posts[0]["headers"]["Request-Id"]) <= 128


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("PENDING", "PENDING"),
        ("TIMEOUT", "PENDING"),
        ("REDIRECT", "PENDING"),
        ("SUCCESS", "PAID"),
        ("EXPIRED", "EXPIRED"),
        ("FAILED", "FAILED"),
        ("CANCELLED", "CANCELLED"),
    ],
)
def test_official_status_mapping(status, expected) -> None:
    adapter = make_adapter(FakeTransport(get_response=status_response(status)))
    result = adapter.check_status("PAY-ABC123", expected_amount=125_000)
    assert result.canonical_status == expected
    assert canonical_status(status) == expected


def test_status_signature_has_no_digest_and_uses_exact_target() -> None:
    transport = FakeTransport(get_response=status_response())
    make_adapter(transport).check_status("PAY-ABC123", expected_amount=125_000)
    sent = transport.gets[0]
    assert sent["url"].endswith("/orders/v1/status/PAY-ABC123")
    assert sent["headers"]["Request-Id"] == "status-request-under-test"
    component = build_signature_component(
        client_id=sent["headers"]["Client-Id"],
        request_id=sent["headers"]["Request-Id"],
        request_timestamp=sent["headers"]["Request-Timestamp"],
        request_target="/orders/v1/status/PAY-ABC123",
    )
    assert sent["headers"]["Signature"] == sign_component(
        component, "sandbox-secret-under-test"
    )


def test_unknown_malformed_and_reference_or_amount_mismatch_fail_closed() -> None:
    cases = [
        {"unexpected": True},
        status_response("UNKNOWN"),
        status_response("SUCCESS", invoice="PAY-OTHER"),
        status_response("SUCCESS", amount=999),
        status_response("SUCCESS", currency="USD"),
    ]
    for response in cases:
        adapter = make_adapter(FakeTransport(get_response=response))
        with pytest.raises(DOKUResponseError):
            adapter.check_status("PAY-ABC123", expected_amount=125_000)


def test_create_rejects_invalid_server_data_and_malformed_provider_response() -> None:
    adapter = make_adapter(FakeTransport(post_response=create_response()))
    for request in [
        make_request(amount=0),
        make_request(currency="USD"),
        make_request(payment_reference=""),
        make_request(payment_reference="X" * 65),
        make_request(order_reference=""),
        make_request(request_id=""),
    ]:
        with pytest.raises(DOKUResponseError):
            adapter.create(request)

    malformed = create_response(order={"invoice_number": "PAY-OTHER", "amount": 125_000})
    with pytest.raises(DOKUResponseError):
        make_adapter(FakeTransport(post_response=malformed)).create(make_request())


def test_create_never_accepts_forged_paid_state() -> None:
    response = create_response(transaction={"status": "SUCCESS"})
    with pytest.raises(DOKUResponseError):
        make_adapter(FakeTransport(post_response=response)).create(make_request())


@pytest.mark.parametrize("error", [TimeoutError("slow"), ConnectionError("offline")])
def test_timeout_and_network_errors_are_normalized_without_provider_details(error) -> None:
    adapter = make_adapter(FakeTransport(error=error))
    with pytest.raises(DOKUTransportError) as caught:
        adapter.create(make_request())
    assert "slow" not in str(caught.value)
    assert "offline" not in str(caught.value)


def test_secret_redaction_and_settings_secret_type() -> None:
    adapter = make_adapter(FakeTransport(post_response=create_response()))
    summary = adapter.safe_config_summary()
    failure = adapter.describe_failure("create", DOKUResponseError("secret?"))
    assert "sandbox-secret-under-test" not in str(summary)
    assert "sandbox-secret-under-test" not in str(failure)
    assert "MCH-TEST-CLIENT" not in str(summary)

    settings = Settings(
        _env_file=None,
        database_url="sqlite+pysqlite:///:memory:",
        doku_sandbox_enabled=True,
        doku_client_id="MCH-TEST",
        doku_secret_key="secret-from-environment-shape",
    )
    assert isinstance(settings.doku_secret_key, SecretStr)


def test_create_accepts_staging_doku_com_hostname() -> None:
    staging_url = "https://staging.doku.com/checkout-link-v2/test-token-12345"
    response = {
        "message": ["SUCCESS"],
        "response": {
            "order": {
                "amount": "125000",
                "invoice_number": "PAY-ABC123",
                "currency": "IDR",
            },
            "payment": {
                "payment_due_date": 60,
                "token_id": "test-token-12345",
                "url": staging_url,
                "expired_date": "20260922020203",
            },
        },
    }
    adapter = make_adapter(FakeTransport(post_response=response))
    created = adapter.create(make_request())
    assert created.payment_url == staging_url
    assert created.payment_url.startswith("https://staging.doku.com/")


def test_create_rejects_non_sandbox_hostname() -> None:
    prod_url = "https://api.doku.com/checkout-link-v2/test-token"
    response = {
        "message": ["SUCCESS"],
        "response": {
            "order": {
                "amount": "125000",
                "invoice_number": "PAY-ABC123",
                "currency": "IDR",
            },
            "payment": {
                "payment_due_date": 60,
                "token_id": "test-token",
                "url": prod_url,
                "expired_date": "20260922020203",
            },
        },
    }
    adapter = make_adapter(FakeTransport(post_response=response))
    with pytest.raises(DOKUResponseError):
        adapter.create(make_request())
