"""COM-009 KlikQRIS MY PG webhook notification parser + signature verifier.

Provider-specific boundary. This module never touches the database, the
canonical payment state machine, or another provider.

Official MY PG contract (sandbox + production):

- Webhook callback sends a JSON body:

    {
      "status": "success",
      "message": "Payment received successfully",
      "data": {
        "order_id": "...",
        "amount_request": 30000,
        "amount_paid": 30021,
        "payment_date": "...",
        "status": "PAID",
        "merchant_id": "...",
        "via": "QRIS",
        "signature": "..."
      }
    }

- ``signature`` inside ``data`` must be matched against the
  ``signature`` from the CREATE response (persisted in
  ``commerce_payments.provider_payload``).
- No static webhook secret is required or used.

Security rules:

- No credential logging.
- Signature verification uses constant-time comparison.
- Raw body is not stored; only a payload digest is persisted.
- Unknown/undocumented statuses fail closed.
- Missing/malformed fields fail closed.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Any, Mapping

from app.services.commerce_payment_webhook_service import (
    NEUTRAL_EXPIRED,
    NEUTRAL_FAILED,
    NEUTRAL_PAID,
    NEUTRAL_PENDING,
    NEUTRAL_UNKNOWN,
    NEUTRAL_UNMAPPED,
    ProviderWebhookEvent,
    ProviderWebhookReason,
)


KLIKQRIS_MYPG_NOTIFICATION_PROVIDER_CODE = "KLIKQRIS_MYPG_SANDBOX"

_MAX_EVENT_ID_LENGTH = 128
_MAX_IDENTIFIER_LENGTH = 64
_MAX_AMOUNT = 10**15
_MAX_PAYLOAD_BYTES = 65_536

_STATUS_MAP: dict[str, str] = {
    "SUCCESS": NEUTRAL_PAID,
    "PAID": NEUTRAL_PAID,
    "SETTLED": NEUTRAL_PAID,
    "PENDING": NEUTRAL_PENDING,
    "UNPAID": NEUTRAL_PENDING,
    "WAITING": NEUTRAL_PENDING,
    "CREATED": NEUTRAL_PENDING,
    "INITIATED": NEUTRAL_PENDING,
    "EXPIRED": NEUTRAL_EXPIRED,
    "EXPIRE": NEUTRAL_EXPIRED,
    "CANCELLED": NEUTRAL_EXPIRED,
    "CANCELED": NEUTRAL_EXPIRED,
    "FAILED": NEUTRAL_FAILED,
    "REFUNDED": NEUTRAL_UNMAPPED,
    "VOIDED": NEUTRAL_UNMAPPED,
}


class KlikQRISMyPGNotificationError(Exception):
    """Safe base error: fixed message, no provider payload, no signature."""

    reason: ProviderWebhookReason = ProviderWebhookReason.MALFORMED

    def __init__(
        self,
        message: str,
        *,
        reason: ProviderWebhookReason | None = None,
    ) -> None:
        super().__init__(message)
        if reason is not None:
            self.reason = reason


class KlikQRISMyPGNotificationConfigError(KlikQRISMyPGNotificationError):
    """Notification verification is not configured (fail closed)."""

    reason = ProviderWebhookReason.MALFORMED


class KlikQRISMyPGNotificationSignatureError(KlikQRISMyPGNotificationError):
    """Missing, malformed, or non-matching notification authentication."""

    reason = ProviderWebhookReason.SIGNATURE_INVALID


class KlikQRISMyPGNotificationPayloadError(KlikQRISMyPGNotificationError):
    """Missing/malformed documented body fields, or non-JSON body."""

    reason = ProviderWebhookReason.MALFORMED


@dataclass(frozen=True)
class KlikQRISMyPGNotificationConfig:
    """Notification verification configuration.

    No static webhook secret: the callback signature is verified
    against the transaction signature returned by CREATE.
    """

    merchant_id: str = ""
    max_body_bytes: int = 65_536

    def validated(self) -> KlikQRISMyPGNotificationConfig:
        merchant_id = (self.merchant_id or "").strip()
        if not merchant_id:
            raise KlikQRISMyPGNotificationConfigError(
                "KlikQRIS MY PG merchant ID is not configured."
            )
        max_body = int(self.max_body_bytes)
        if not 1_024 <= max_body <= 1_048_576:
            raise KlikQRISMyPGNotificationConfigError(
                "KlikQRIS MY PG notification body limit is out of range."
            )
        return KlikQRISMyPGNotificationConfig(
            merchant_id=merchant_id,
            max_body_bytes=max_body,
        )

    @classmethod
    def from_settings(cls, settings: Any) -> KlikQRISMyPGNotificationConfig:
        return cls(
            merchant_id=str(
                getattr(settings, "klikqris_mypg_merchant_id", "") or ""
            ),
            max_body_bytes=int(
                getattr(settings, "klikqris_mypg_webhook_max_body_bytes", 65_536)
            ),
        ).validated()


def normalize_notification_status(raw_status: str | None) -> str:
    """Map one documented MY PG notification status; anything else fails closed."""
    normalized = (raw_status or "").strip().upper()
    return _STATUS_MAP.get(normalized, NEUTRAL_UNKNOWN)


def parse_notification_amount(value: Any) -> int:
    """Parse a documented ``amount`` without ever accepting a fraction."""
    if isinstance(value, bool) or value is None:
        raise KlikQRISMyPGNotificationPayloadError("Malformed notification amount.")
    if isinstance(value, int):
        amount = value
    elif isinstance(value, float):
        if not value.is_integer():
            raise KlikQRISMyPGNotificationPayloadError("Malformed notification amount.")
        amount = int(value)
    elif isinstance(value, str):
        text = value.strip().replace(",", "")
        try:
            float_val = float(text)
        except ValueError:
            raise KlikQRISMyPGNotificationPayloadError("Malformed notification amount.")
        if not float_val.is_integer():
            raise KlikQRISMyPGNotificationPayloadError("Malformed notification amount.")
        amount = int(float_val)
    else:
        raise KlikQRISMyPGNotificationPayloadError("Malformed notification amount.")
    if not 0 < amount <= _MAX_AMOUNT:
        raise KlikQRISMyPGNotificationPayloadError("Malformed notification amount.")
    return amount


def _parse_signature(value: str | None) -> str:
    raw = (value or "").strip()
    if not raw:
        raise KlikQRISMyPGNotificationSignatureError("Missing notification signature.")
    return raw


def _constant_time_verify(
    provided: str,
    expected: str,
) -> None:
    """Verify signatures with constant-time comparison."""
    expected_clean = (expected or "").strip()
    provided_clean = (provided or "").strip()
    if not expected_clean:
        raise KlikQRISMyPGNotificationSignatureError(
            "No expected signature available for verification."
        )
    if not provided_clean:
        raise KlikQRISMyPGNotificationSignatureError(
            "Missing notification signature."
        )
    if not hmac.compare_digest(provided_clean, expected_clean):
        raise KlikQRISMyPGNotificationSignatureError(
            "Notification signature verification failed."
        )


def _build_event_id(
    *,
    provider_code: str,
    order_id: str,
    status: str,
    payment_date: str | None,
    signature: str | None,
) -> str:
    """Deterministic idempotency identity from documented fields only.

    No raw signature stored; a hash digest is used instead.
    """
    digest = hashlib.sha256(
        "|".join(
            [
                provider_code,
                order_id,
                status,
                payment_date or "",
                signature or "",
            ]
        ).encode("utf-8")
    ).hexdigest()
    return f"mypg-{digest[:32]}"


def build_notification_event(
    *,
    config: KlikQRISMyPGNotificationConfig,
    headers: Mapping[str, Any],
    raw_body: bytes,
    request_path: str,
    expected_signature: str,
    server_amount: int | None = None,
    provider_payable_amount: int | None = None,
) -> ProviderWebhookEvent:
    """Verify authenticity, then parse one MY PG notification.

    Raises :class:`KlikQRISMyPGNotificationSignatureError`
    (missing/malformed/non-matching authentication) or
    :class:`KlikQRISMyPGNotificationPayloadError` (malformed documented body).
    Never raises with a secret or raw signature inside the message.

    ``server_amount`` is the canonical CommercePayment.amount used to
    verify ``data.amount_request``.  ``provider_payable_amount`` is the
    persisted provider ``payable_amount`` used to verify
    ``data.amount_paid``.
    """
    checked = config.validated()
    if len(raw_body) > checked.max_body_bytes:
        raise KlikQRISMyPGNotificationPayloadError(
            "Notification body too large.",
            reason=ProviderWebhookReason.BODY_TOO_LARGE,
        )

    payload = _parse_notification_body(raw_body)
    data = _required_mapping(payload, "data")

    order_id = _required_text(
        data, "order_id", max_length=_MAX_IDENTIFIER_LENGTH
    )
    merchant_id = _required_text(
        data, "merchant_id", max_length=_MAX_IDENTIFIER_LENGTH
    )
    if merchant_id != checked.merchant_id:
        raise KlikQRISMyPGNotificationSignatureError(
            "Notification merchant identity mismatch."
        )

    amount_request = parse_notification_amount(
        _first_present(data, "amount_request")
    )
    amount_paid = parse_notification_amount(
        _first_present(data, "amount_paid")
    )
    raw_status = _required_text(data, "status", max_length=32)
    payment_date = _optional_text(data, "payment_date", max_length=64)
    signature = _optional_text(data, "signature", max_length=128) or ""

    normalized = normalize_notification_status(raw_status)
    if normalized == NEUTRAL_UNKNOWN:
        raise KlikQRISMyPGNotificationPayloadError(
            "Undocumented MY PG notification status."
        )

    if server_amount is not None and amount_request != server_amount:
        raise KlikQRISMyPGNotificationPayloadError(
            "Notification amount_request does not match server-side payment amount."
        )
    if provider_payable_amount is not None and amount_paid != provider_payable_amount:
        raise KlikQRISMyPGNotificationPayloadError(
            "Notification amount_paid does not match persisted provider payable amount."
        )

    _constant_time_verify(
        provided=signature,
        expected=expected_signature,
    )

    event_id = _build_event_id(
        provider_code=KLIKQRIS_MYPG_NOTIFICATION_PROVIDER_CODE,
        order_id=order_id,
        status=raw_status,
        payment_date=payment_date,
        signature=signature,
    )

    return ProviderWebhookEvent(
        provider_code=KLIKQRIS_MYPG_NOTIFICATION_PROVIDER_CODE,
        provider_event_id=event_id,
        provider_reference=order_id,
        status=normalize_notification_status(raw_status),
        raw_status=raw_status,
        amount=amount_request,
        currency="IDR",
        provider_timestamp=payment_date,
        occurred_at=payment_date,
        payload_digest=hashlib.sha256(raw_body).hexdigest(),
    )


def _parse_notification_body(raw_body: bytes) -> dict[str, Any]:
    if not raw_body:
        raise KlikQRISMyPGNotificationPayloadError("Empty notification body.")
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise KlikQRISMyPGNotificationPayloadError("Malformed notification body.")
    if not isinstance(payload, dict):
        raise KlikQRISMyPGNotificationPayloadError("Malformed notification body.")
    return payload


def _required_mapping(payload: dict[str, Any], key: str) -> dict[str, Any]:
    value = payload.get(key)
    if not isinstance(value, dict):
        raise KlikQRISMyPGNotificationPayloadError("Malformed notification body.")
    return value


def _required_text(
    mapping: dict[str, Any], key: str, *, max_length: int
) -> str:
    value = mapping.get(key)
    if isinstance(value, str):
        text = value.strip()
        if text and len(text) <= max_length:
            return text
    raise KlikQRISMyPGNotificationPayloadError("Malformed notification body.")


def _optional_text(
    mapping: dict[str, Any], key: str, *, max_length: int
) -> str | None:
    value = mapping.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise KlikQRISMyPGNotificationPayloadError("Malformed notification body.")
    text = value.strip()
    if not text or len(text) > max_length:
        return None
    return text


def _first_present(payload: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in payload and payload[key] not in (None, ""):
            return payload[key]
    lowered = {str(key).lower(): val for key, val in payload.items()}
    for key in keys:
        val = lowered.get(key.lower())
        if val not in (None, ""):
            return val
    return None
