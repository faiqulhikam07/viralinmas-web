"""COM-009 KlikQRIS MY PG webhook notification parser + signature verifier.

Provider-specific boundary. This module never touches the database, the
canonical payment state machine, or another provider.

Official MY PG contract (sandbox):

- Webhook callback sends a JSON body with the transaction notification.
- ``signature`` callback must be matched against ``signature`` transaction
  from the create response.
- The expected provider transaction signature must be available securely
  for verification (stored in ``commerce_payments.provider_payload``).

Security rules:

- No credential logging.
- Signature verification uses constant-time comparison.
- Raw body is not stored; only a payload digest is persisted.
- Unknown/undocumented statuses fail closed.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping

from pydantic import SecretStr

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
KLIKQRIS_MYPG_SIGNATURE_PREFIX = "KLIKQRIS:"

_MAX_EVENT_ID_LENGTH = 128
_MAX_IDENTIFIER_LENGTH = 64
_MAX_AMOUNT = 10**15

_SANDBOX_HOSTS = {"klikqris.com"}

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
    """Notification verification configuration."""

    secret_key: SecretStr | str | None = None
    merchant_id: str = ""
    max_body_bytes: int = 65_536

    def validated(self) -> KlikQRISMyPGNotificationConfig:
        secret = _secret_value(self.secret_key)
        if not secret:
            raise KlikQRISMyPGNotificationConfigError(
                "KlikQRIS MY PG notification secret is not configured."
            )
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
            secret_key=self.secret_key,
            merchant_id=merchant_id,
            max_body_bytes=max_body,
        )

    @classmethod
    def from_settings(cls, settings: Any) -> KlikQRISMyPGNotificationConfig:
        return cls(
            secret_key=getattr(settings, "klikqris_mypg_webhook_secret", None),
            merchant_id=str(
                getattr(settings, "klikqris_mypg_merchant_id", "") or ""
            ),
            max_body_bytes=int(
                getattr(settings, "klikqris_mypg_webhook_max_body_bytes", 65_536)
            ),
        ).validated()


def _secret_value(secret: SecretStr | str | None) -> str:
    if secret is None:
        return ""
    if isinstance(secret, SecretStr):
        return secret.get_secret_value()
    return str(secret)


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


def _parse_signature_header(value: str | None) -> str:
    raw = (value or "").strip()
    if not raw:
        raise KlikQRISMyPGNotificationSignatureError("Missing notification signature.")
    scheme, separator, payload = raw.partition("=")
    if not separator or scheme.strip().upper() != "HMACSHA256":
        raise KlikQRISMyPGNotificationSignatureError("Malformed notification signature.")
    payload = payload.strip()
    if not payload:
        raise KlikQRISMyPGNotificationSignatureError("Malformed notification signature.")
    return raw


def _verify_signature(
    *,
    config: KlikQRISMyPGNotificationConfig,
    raw_body: bytes,
    provided_signature: str,
    expected_signature: str,
) -> None:
    """Verify the notification signature against the expected transaction signature.

    The expected signature comes from the create response (stored in
    ``provider_payload``). The provided signature comes from the webhook
    callback header/body.
    """
    expected = (expected_signature or "").strip()
    if not expected:
        raise KlikQRISMyPGNotificationSignatureError(
            "No expected signature available for verification."
        )
    if not hmac.compare_digest(provided_signature, expected):
        raise KlikQRISMyPGNotificationSignatureError(
            "Notification signature verification failed."
        )


def build_notification_event(
    *,
    config: KlikQRISMyPGNotificationConfig,
    headers: Mapping[str, Any],
    raw_body: bytes,
    request_path: str,
    expected_signature: str,
) -> ProviderWebhookEvent:
    """Verify authenticity, then parse one MY PG notification.

    Raises :class:`KlikQRISMyPGNotificationSignatureError`
    (missing/malformed/non-matching authentication) or
    :class:`KlikQRISMyPGNotificationPayloadError` (malformed documented body).
    Never raises with a secret or raw signature inside the message.
    """
    checked = config.validated()
    if len(raw_body) > checked.max_body_bytes:
        raise KlikQRISMyPGNotificationPayloadError(
            "Notification body too large.",
            reason=ProviderWebhookReason.BODY_TOO_LARGE,
        )

    payload = _parse_notification_body(raw_body)
    order = _required_mapping(payload, "order")
    transaction = _required_mapping(payload, "transaction")

    order_id = _required_text(
        order, "order_id", "id_merchant", max_length=_MAX_IDENTIFIER_LENGTH
    )
    amount = parse_notification_amount(_first_present(order, "amount", "total_amount", "nominal"))
    raw_status = _required_text(transaction, "status", max_length=32)

    merchant_id = _optional_text(order, "id_merchant", max_length=_MAX_IDENTIFIER_LENGTH)
    if merchant_id and merchant_id != checked.merchant_id:
        raise KlikQRISMyPGNotificationSignatureError(
            "Notification merchant identity mismatch."
        )

    # Verify signature against the expected transaction signature.
    provided_signature_header = _header_value(headers, "Signature")
    if not provided_signature_header:
        # Also check the body for a signature field.
        provided_signature_header = _optional_text(transaction, "signature", max_length=128) or ""
    _verify_signature(
        config=checked,
        raw_body=raw_body,
        provided_signature=provided_signature_header,
        expected_signature=expected_signature,
    )

    return ProviderWebhookEvent(
        provider_code=KLIKQRIS_MYPG_NOTIFICATION_PROVIDER_CODE,
        provider_event_id=_required_text(
            transaction, "transaction_id", "request_id", max_length=_MAX_EVENT_ID_LENGTH
        ),
        provider_reference=order_id,
        status=normalize_notification_status(raw_status),
        raw_status=raw_status,
        amount=amount,
        currency="IDR",
        provider_timestamp=_optional_text(transaction, "date", max_length=64),
        occurred_at=_optional_text(transaction, "date", max_length=64),
        service_id=_optional_text(_first_present(payload, "service"), "id", max_length=64),
        channel_id=_optional_text(_first_present(payload, "channel"), "id", max_length=64),
        payload_digest=hashlib.sha256(raw_body).hexdigest(),
    )


def _required_mapping(payload: dict[str, Any], key: str) -> dict[str, Any]:
    value = payload.get(key)
    if not isinstance(value, dict):
        raise KlikQRISMyPGNotificationPayloadError("Malformed notification body.")
    return value


def _required_text(
    mapping: dict[str, Any], *keys: str, max_length: int
) -> str:
    for key in keys:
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


def _header_value(headers: Mapping[str, Any], name: str) -> str | None:
    value = None
    try:
        value = headers.get(name)
    except AttributeError:
        value = None
    if value is None:
        lowered = {str(key).lower(): item for key, item in dict(headers).items()}
        value = lowered.get(name.lower())
    if value is None:
        return None
    return str(value).strip()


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
