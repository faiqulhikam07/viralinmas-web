import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

import hashlib
from datetime import datetime, timezone

import pytest
from pydantic import SecretStr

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

TEST_SECRET = "sandbox-key-under-test"
TEST_MERCHANT_ID = "MERCHANT-UNDER-TEST"
REQUEST_TIMESTAMP = "2026-09-23T02:00:00Z"


def notification_body(
    *,
    order_id: str = "ORD-TEST-1",
    amount=20000,
    status: str = "SUCCESS",
    transaction_id: str = "txn-1",
) -> dict:
    return {
        "order": {
            "order_id": order_id,
            "amount": amount,
            "id_merchant": TEST_MERCHANT_ID,
        },
        "transaction": {
            "status": status,
            "transaction_id": transaction_id,
            "date": "2026-09-23T02:00:00Z",
            "signature": "expected-signature-from-create",
        },
        "service": {"id": "QRIS", "name": "QRIS"},
        "channel": {"id": "QRIS_MYPG", "name": "QRIS-MYPG"},
    }


def raw_body(payload) -> bytes:
    if isinstance(payload, bytes):
        return payload
    return __import__("json", fromlist=["dumps"]).dumps(
        payload, separators=(",", ":"), sort_keys=False
    ).encode("utf-8")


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


def test_config_fails_closed_on_missing_secret() -> None:
    with pytest.raises(KlikQRISMyPGNotificationConfigError):
        KlikQRISMyPGNotificationConfig.from_settings(
            type("S", (), {
                "klikqris_mypg_webhook_secret": None,
                "klikqris_mypg_merchant_id": TEST_MERCHANT_ID,
                "klikqris_mypg_webhook_max_body_bytes": 65536,
            })()
        )


def test_config_fails_closed_on_missing_merchant_id(monkeypatch) -> None:
    with pytest.raises(KlikQRISMyPGNotificationConfigError):
        KlikQRISMyPGNotificationConfig.from_settings(
            type("S", (), {
                "klikqris_mypg_webhook_secret": TEST_SECRET,
                "klikqris_mypg_merchant_id": "",
                "klikqris_mypg_webhook_max_body_bytes": 65536,
            })()
        )


def test_build_event_parses_documented_fields() -> None:
    config = KlikQRISMyPGNotificationConfig(
        secret_key=SecretStr(TEST_SECRET), merchant_id=TEST_MERCHANT_ID
    )
    body = raw_body(
        notification_body(
            order_id="ORD-TEST-1", amount=20000, status="SUCCESS"
        )
    )
    event = build_notification_event(
        config=config,
        headers={"Signature": "expected-signature-from-create"},
        raw_body=body,
        request_path="/api/v1/commerce/webhooks/klikqris-mypg",
        expected_signature="expected-signature-from-create",
    )
    assert event.provider_code == KLIKQRIS_MYPG_NOTIFICATION_PROVIDER_CODE
    assert event.provider_event_id == "txn-1"
    assert event.provider_reference == "ORD-TEST-1"
    assert event.status == NEUTRAL_PAID
    assert event.raw_status == "SUCCESS"
    assert event.amount == 20000
    assert event.currency == "IDR"
    assert event.provider_timestamp == REQUEST_TIMESTAMP
    assert event.occurred_at == "2026-09-23T02:00:00Z"
    assert event.service_id == "QRIS"
    assert event.channel_id == "QRIS_MYPG"
    assert event.payload_digest == hashlib.sha256(body).hexdigest()


def test_signature_mismatch_is_rejected() -> None:
    config = KlikQRISMyPGNotificationConfig(
        secret_key=SecretStr(TEST_SECRET), merchant_id=TEST_MERCHANT_ID
    )
    body = raw_body(
        notification_body(
            order_id="ORD-TEST-1", amount=20000, status="SUCCESS"
        )
    )
    with pytest.raises(KlikQRISMyPGNotificationSignatureError):
        build_notification_event(
            config=config,
            headers={"Signature": "wrong-signature"},
            raw_body=body,
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature="expected-signature-from-create",
        )


def test_missing_signature_is_rejected() -> None:
    config = KlikQRISMyPGNotificationConfig(
        secret_key=SecretStr(TEST_SECRET), merchant_id=TEST_MERCHANT_ID
    )
    body = raw_body(
        notification_body(
            order_id="ORD-TEST-1", amount=20000, status="SUCCESS"
        )
    )
    with pytest.raises(KlikQRISMyPGNotificationSignatureError):
        build_notification_event(
            config=config,
            headers={},
            raw_body=body,
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature="different-expected-signature",
        )


def test_body_too_large_is_rejected() -> None:
    config = KlikQRISMyPGNotificationConfig.from_settings(
        type("S", (), {
            "klikqris_mypg_webhook_secret": TEST_SECRET,
            "klikqris_mypg_merchant_id": TEST_MERCHANT_ID,
            "klikqris_mypg_webhook_max_body_bytes": 1024,
        })()
    )
    body = raw_body(notification_body())
    body_with_padding = body + b"x" * 2000
    with pytest.raises(KlikQRISMyPGNotificationPayloadError) as exc_info:
        build_notification_event(
            config=config,
            headers={"Signature": "expected-signature-from-create"},
            raw_body=body_with_padding,
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature="expected-signature-from-create",
        )
    assert exc_info.value.reason.value == "body-too-large"


def test_merchant_id_mismatch_is_rejected() -> None:
    config = KlikQRISMyPGNotificationConfig(
        secret_key=SecretStr(TEST_SECRET), merchant_id=TEST_MERCHANT_ID
    )
    body = raw_body(
        notification_body(
            order_id="ORD-TEST-1",
            amount=20000,
            status="SUCCESS",
        )
    )
    payload = __import__("json", fromlist=["loads"]).loads(body)
    payload["order"]["id_merchant"] = "WRONG-MERCHANT"
    with pytest.raises(KlikQRISMyPGNotificationSignatureError):
        build_notification_event(
            config=config,
            headers={"Signature": "expected-signature-from-create"},
            raw_body=raw_body(payload),
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature="expected-signature-from-create",
        )


def test_non_success_notifications_never_forge_paid() -> None:
    config = KlikQRISMyPGNotificationConfig(
        secret_key=SecretStr(TEST_SECRET), merchant_id=TEST_MERCHANT_ID
    )
    for status in ("PENDING", "FAILED", "EXPIRED", "REFUNDED"):
        body = raw_body(
            notification_body(
                order_id="ORD-TEST-1", amount=20000, status=status
            )
        )
        event = build_notification_event(
            config=config,
            headers={"Signature": "expected-signature-from-create"},
            raw_body=body,
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature="expected-signature-from-create",
        )
        assert event.status in {NEUTRAL_PENDING, NEUTRAL_FAILED, NEUTRAL_EXPIRED, NEUTRAL_UNMAPPED}


def test_errors_never_carry_secret_or_signature() -> None:
    config = KlikQRISMyPGNotificationConfig(
        secret_key=SecretStr(TEST_SECRET), merchant_id=TEST_MERCHANT_ID
    )
    body = raw_body(notification_body())
    with pytest.raises(KlikQRISMyPGNotificationSignatureError) as caught:
        build_notification_event(
            config=config,
            headers={"Signature": "HMACSHA256=" + "A" * 44},
            raw_body=body,
            request_path="/api/v1/commerce/webhooks/klikqris-mypg",
            expected_signature="expected-signature-from-create",
        )
    text = str(caught.value)
    assert TEST_SECRET not in text
    assert "A" * 44 not in text


def test_malformed_body_is_rejected() -> None:
    config = KlikQRISMyPGNotificationConfig(
        secret_key=SecretStr(TEST_SECRET), merchant_id=TEST_MERCHANT_ID
    )
    for bad_body in [b"not-json", b"", b"[]", b'{"order":}']:
        with pytest.raises(KlikQRISMyPGNotificationPayloadError):
            build_notification_event(
                config=config,
                headers={"Signature": "expected-signature-from-create"},
                raw_body=bad_body,
                request_path="/api/v1/commerce/webhooks/klikqris-mypg",
                expected_signature="expected-signature-from-create",
            )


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
