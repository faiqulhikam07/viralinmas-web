import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

import hashlib
from datetime import datetime, timezone

import pytest

from app.services.klikqris_mypg_notification import (
    KLIKQRIS_MYPG_NOTIFICATION_PROVIDER_CODE,
    KlikQRISMyPGNotificationConfig,
    KlikQRISMyPGNotificationConfigError,
    KlikQRISMyPGNotificationError,
    KlikQRISMyPGNotificationPayloadError,
    KlikQRISMyPGNotificationSignatureError,
    build_notification_event,
    normalize_notification_status,
    parse_notification_amount,
)
from app.services.commerce_payment_webhook_service import (
    NEUTRAL_EXPIRED,
    NEUTRAL_FAILED,
    NEUTRAL_PAID,
    NEUTRAL_PENDING,
    NEUTRAL_UNKNOWN,
    NEUTRAL_UNMAPPED,
)

TEST_MERCHANT_ID = "MERCHANT-UNDER-TEST"
TEST_SIGNATURE = "sig-from-create-response"
REQUEST_TIMESTAMP = "2026-09-23T02:00:00Z"


def mypg_payload(
    *,
    order_id: str = "ORD-TEST-1",
    amount_request: int = 20000,
    amount_paid: int = 20021,
    status: str = "PAID",
    merchant_id: str = TEST_MERCHANT_ID,
    payment_date: str = "2026-09-23T02:00:00Z",
    signature: str = TEST_SIGNATURE,
    via: str = "QRIS",
) -> dict:
    return {
        "status": "success",
        "message": "Payment received successfully",
        "data": {
            "order_id": order_id,
            "amount_request": amount_request,
            "amount_paid": amount_paid,
            "payment_date": payment_date,
            "status": status,
            "merchant_id": merchant_id,
            "via": via,
            "signature": signature,
        },
    }


def raw_body(payload: dict) -> bytes:
    import json

    return json.dumps(
        payload, separators=(",", ":"), sort_keys=False
    ).encode("utf-8")


def config(**overrides) -> KlikQRISMyPGNotificationConfig:
    base = {"merchant_id": TEST_MERCHANT_ID}
    base.update(overrides)
    return KlikQRISMyPGNotificationConfig(**base)


def test_normalize_notification_status() -> None:
    assert normalize_notification_status("SUCCESS") == NEUTRAL_PAID
    assert normalize_notification_status("success") == NEUTRAL_PAID
    assert normalize_notification_status("PAID") == NEUTRAL_PAID
    assert normalize_notification_status("SETTLED") == NEUTRAL_PAID
    assert normalize_notification_status("PENDING") == NEUTRAL_PENDING
    assert normalize_notification_status("UNPAID") == NEUTRAL_PENDING
    assert normalize_notification_status("WAITING") == NEUTRAL_PENDING
    assert normalize_notification_status("CREATED") == NEUTRAL_PENDING
    assert normalize_notification_status("INITIATED") == NEUTRAL_PENDING
    assert normalize_notification_status("EXPIRED") == NEUTRAL_EXPIRED
    assert normalize_notification_status("EXPIRE") == NEUTRAL_EXPIRED
    assert normalize_notification_status("CANCELLED") == NEUTRAL_EXPIRED
    assert normalize_notification_status("CANCELED") == NEUTRAL_EXPIRED
    assert normalize_notification_status("FAILED") == NEUTRAL_FAILED
    assert normalize_notification_status("REFUNDED") == NEUTRAL_UNMAPPED
    assert normalize_notification_status("VOIDED") == NEUTRAL_UNMAPPED
    assert normalize_notification_status("UNKNOWN_STATUS") == NEUTRAL_UNKNOWN
    assert normalize_notification_status("") == NEUTRAL_UNKNOWN
    assert normalize_notification_status(None) == NEUTRAL_UNKNOWN


@pytest.mark.parametrize(
    ("value", "expected"),
    [(20000, 20000), (20000.00, 20000), ("20000", 20000), ("20000.00", 20000)],
)
def test_documented_amount_shapes_are_parsed(value, expected) -> None:
    assert parse_notification_amount(value) == expected


@pytest.mark.parametrize("value", [0, -1, 20000.5, "abc", "", None, True, 10**16])
def test_undocumented_amount_shapes_fail_closed(value) -> None:
    with pytest.raises(KlikQRISMyPGNotificationPayloadError):
        parse_notification_amount(value)


def test_config_fails_closed_on_missing_merchant_id() -> None:
    with pytest.raises(KlikQRISMyPGNotificationConfigError):
        config(merchant_id="").validated()


def test_config_no_webhook_secret_required() -> None:
    cfg = KlikQRISMyPGNotificationConfig(merchant_id=TEST_MERCHANT_ID)
    assert cfg.validated().merchant_id == TEST_MERCHANT_ID


def test_official_payload_paid_happy_path() -> None:
    body = raw_body(mypg_payload())
    event = build_notification_event(
        config=config(),
        headers={},
        raw_body=body,
        request_path="/api/v1/commerce/webhooks/klikqris-mypg",
        expected_signature=TEST_SIGNATURE,
        server_amount=20000,
        provider_payable_amount=20021,
    )
    assert event.provider_code == KLIKQRIS_MYPG_NOTIFICATION_PROVIDER_CODE
    assert event.provider_reference == "ORD-TEST-1"
    assert event.status == NEUTRAL_PAID
    assert event.raw_status == "PAID"
    assert event.amount == 20000
    assert event.currency == "IDR"
    assert event.provider_timestamp == REQUEST_TIMESTAMP
    assert event.occurred_at == REQUEST_TIMESTAMP
    assert event.payload_digest == hashlib.sha256(body).hexdigest()
    assert event.provider_event_id.startswith("mypg-")
    assert len(event.provider_event_id) <= 128


def test_official_payload_expired() -> None:
    body = raw_body(
        mypg_payload(status="EXPIRED", signature="different-sig")
    )
    event = build_notification_event(
        config=config(),
        headers={},
        raw_body=body,
        request_path="/api/v1/commerce/webhooks/klikqris-mypg",
        expected_signature="different-sig",
        server_amount=20000,
        provider_payable_amount=20021,
    )
    assert event.status == NEUTRAL_EXPIRED
    assert event.raw_status == "EXPIRED"


def test_missing_data_is_rejected() -> None:
    body = raw_body({"status": "success", "message": "no data"})
    with pytest.raises(KlikQRISMyPGNotificationPayloadError):
        build_notification_event(
            config=config(),
            headers={},
            raw_body=body,
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature=TEST_SIGNATURE,
        )


def test_missing_signature_is_rejected() -> None:
    body = raw_body(
        mypg_payload(signature="", payment_date="2026-09-23T02:00:00Z")
    )
    with pytest.raises(KlikQRISMyPGNotificationSignatureError):
        build_notification_event(
            config=config(),
            headers={},
            raw_body=body,
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature=TEST_SIGNATURE,
        )


def test_wrong_signature_is_rejected() -> None:
    body = raw_body(mypg_payload(signature=TEST_SIGNATURE))
    with pytest.raises(KlikQRISMyPGNotificationSignatureError):
        build_notification_event(
            config=config(),
            headers={},
            raw_body=body,
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature="wrong-expected-signature",
        )


def test_merchant_mismatch_is_rejected() -> None:
    body = raw_body(
        mypg_payload(merchant_id="WRONG-MERCHANT", signature=TEST_SIGNATURE)
    )
    with pytest.raises(KlikQRISMyPGNotificationSignatureError):
        build_notification_event(
            config=config(),
            headers={},
            raw_body=body,
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature=TEST_SIGNATURE,
        )


def test_order_id_is_provider_reference() -> None:
    body = raw_body(mypg_payload(order_id="ORD-OTHER", signature=TEST_SIGNATURE))
    event = build_notification_event(
        config=config(),
        headers={},
        raw_body=body,
        request_path="/api/v1/commerce/webhooks/klikqris-mypg",
        expected_signature=TEST_SIGNATURE,
        server_amount=20000,
        provider_payable_amount=20021,
    )
    assert event.provider_reference == "ORD-OTHER"


def test_amount_request_mismatch_is_rejected() -> None:
    body = raw_body(mypg_payload(amount_request=99999, signature=TEST_SIGNATURE))
    with pytest.raises(KlikQRISMyPGNotificationPayloadError):
        build_notification_event(
            config=config(),
            headers={},
            raw_body=body,
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature=TEST_SIGNATURE,
            server_amount=20000,
        )


def test_amount_paid_mismatch_is_rejected() -> None:
    body = raw_body(mypg_payload(amount_paid=99999, signature=TEST_SIGNATURE))
    with pytest.raises(KlikQRISMyPGNotificationPayloadError):
        build_notification_event(
            config=config(),
            headers={},
            raw_body=body,
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature=TEST_SIGNATURE,
            server_amount=20000,
            provider_payable_amount=20021,
        )


def test_malformed_amount_request_is_rejected() -> None:
    body = raw_body(
        mypg_payload(amount_request="not-a-number", signature=TEST_SIGNATURE)
    )
    with pytest.raises(KlikQRISMyPGNotificationPayloadError):
        build_notification_event(
            config=config(),
            headers={},
            raw_body=body,
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature=TEST_SIGNATURE,
            server_amount=20000,
        )


def test_unknown_status_is_rejected() -> None:
    body = raw_body(
        mypg_payload(status="BOGUS", signature=TEST_SIGNATURE)
    )
    with pytest.raises(KlikQRISMyPGNotificationPayloadError):
        build_notification_event(
            config=config(),
            headers={},
            raw_body=body,
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature=TEST_SIGNATURE,
            server_amount=20000,
            provider_payable_amount=20021,
        )


def test_duplicate_callback_same_event_id() -> None:
    body = raw_body(mypg_payload(signature=TEST_SIGNATURE))
    event1 = build_notification_event(
        config=config(),
        headers={},
        raw_body=body,
        request_path="/api/v1/commerce/webhooks/klikqris-mypg",
        expected_signature=TEST_SIGNATURE,
        server_amount=20000,
        provider_payable_amount=20021,
    )
    event2 = build_notification_event(
        config=config(),
        headers={},
        raw_body=body,
        request_path="/api/v1/commerce/webhooks/klikqris-mypg",
        expected_signature=TEST_SIGNATURE,
        server_amount=20000,
        provider_payable_amount=20021,
    )
    assert event1.provider_event_id == event2.provider_event_id
    assert event1.provider_reference == event2.provider_reference


def test_event_id_not_raw_signature() -> None:
    body = raw_body(mypg_payload(signature=TEST_SIGNATURE))
    event = build_notification_event(
        config=config(),
        headers={},
        raw_body=body,
        request_path="/api/v1/commerce/webhooks/klikqris-mypg",
        expected_signature=TEST_SIGNATURE,
        server_amount=20000,
        provider_payable_amount=20021,
    )
    assert event.provider_event_id != TEST_SIGNATURE
    assert TEST_SIGNATURE not in event.provider_event_id


def test_errors_never_carry_signature() -> None:
    body = raw_body(
        mypg_payload(signature=TEST_SIGNATURE, payment_date=REQUEST_TIMESTAMP)
    )
    with pytest.raises(KlikQRISMyPGNotificationSignatureError):
        build_notification_event(
            config=config(),
            headers={},
            raw_body=body,
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature="wrong-sig",
        )


def test_malformed_body_is_rejected() -> None:
    for bad_body in [b"not-json", b"", b"[]", b'{"status":"success"}']:
        with pytest.raises(KlikQRISMyPGNotificationPayloadError):
            build_notification_event(
                config=config(),
                headers={},
                raw_body=bad_body,
                request_path="/api/v1/commerce/webhooks/klikqris-mypg",
                expected_signature=TEST_SIGNATURE,
            )


def test_body_too_large_is_rejected() -> None:
    big_cfg = KlikQRISMyPGNotificationConfig(
        merchant_id=TEST_MERCHANT_ID, max_body_bytes=1024
    ).validated()
    body = raw_body(mypg_payload())
    with pytest.raises(KlikQRISMyPGNotificationPayloadError) as exc_info:
        build_notification_event(
            config=big_cfg,
            headers={},
            raw_body=body + b"x" * 2000,
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature=TEST_SIGNATURE,
        )
    assert exc_info.value.reason.value == "body-too-large"


def test_non_success_notifications_never_forge_paid() -> None:
    for status in ("PENDING", "FAILED", "EXPIRED", "REFUNDED"):
        body = raw_body(mypg_payload(status=status, signature=TEST_SIGNATURE))
        event = build_notification_event(
            config=config(),
            headers={},
            raw_body=body,
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature=TEST_SIGNATURE,
            server_amount=20000,
            provider_payable_amount=20021,
        )
        assert event.status in {NEUTRAL_PENDING, NEUTRAL_FAILED, NEUTRAL_EXPIRED, NEUTRAL_UNMAPPED}


def test_event_table_schema_is_durable_and_safe() -> None:
    from app.models import CommercePaymentWebhookEvent

    table = CommercePaymentWebhookEvent.__table__
    fk_targets = {fk.column.table.name for fk in table.foreign_keys}
    assert fk_targets == {"commerce_payments"}

    unique_indexes = [index for index in table.indexes if index.unique]
    assert len(unique_indexes) == 1
    only = unique_indexes[0]
    assert [column.name for column in only.columns] == [
        "provider_code",
        "provider_event_id",
    ]

    column_names = {column.name for column in table.columns}
    assert column_names.isdisjoint(
        {"signature", "secret", "token", "credential", "raw_body", "body"}
    )
    assert "payload_digest" in column_names