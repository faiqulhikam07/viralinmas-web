"""COM-008 provider-neutral gateway compatibility spike (WEB domain only).

No live provider call, no credential, no secret, no Payment Bot touch:

- GoPay / GoPay Merchant: ACCESS NOT VERIFIED. This module invents no
  endpoint, payload, or signature scheme. It only declares what a future
  real adapter must satisfy against the existing provider-neutral
  contract in ``commerce_payment_providers``.
- KlikQRIS sandbox: used only as a dev-spike mapping target. No sandbox
  credential is read here; a future sandbox adapter must live behind the
  same neutral boundary and must never set PAID by itself.

Security invariants (kept from COM-007):

- Webhook handling (future COM-009) must be idempotent, signature
  fail-closed, raw credential/signature never logged.
- PAID must never be forgeable from frontend/admin input.
- Amount/order identity must always be verified server-side against the
  ``CommerceOrder``/``CommercePayment`` record.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


GATEWAY_ACCESS_NOT_VERIFIED = "ACCESS NOT VERIFIED"

REQUIRED_ADAPTER_CAPABILITIES = (
    "create_payment",
    "check_status",
    "webhook_callback",
    "provider_reference",
    "amount",
    "expiry",
    "idempotency",
    "signature_verification",
)

REQUIRED_ENV_CONFIG_NAMES = (
    "COMMERCE_PAYMENT_GATEWAY_ENABLED",
    "COMMERCE_PAYMENT_GATEWAY_PROVIDER",
    "COMMERCE_PAYMENT_GATEWAY_BASE_URL",
    "COMMERCE_PAYMENT_GATEWAY_MERCHANT_ID",
    "COMMERCE_PAYMENT_GATEWAY_API_KEY",
    "COMMERCE_PAYMENT_GATEWAY_WEBHOOK_SECRET",
    "COMMERCE_PAYMENT_GATEWAY_SANDBOX_MODE",
)


@dataclass(frozen=True)
class GatewayCreateMapping:
    """Neutral field mapping a future adapter must provide on create.

    Values are produced server-side from the order/payment record.
    ``client_payload`` intentionally carries no amount/identity trust:
    the domain service re-derives amount/currency from ``CommerceOrder``.
    """

    payment_reference: str
    order_reference: str
    amount: int
    currency: str
    request_id: str
    expires_at: datetime | None = None
    client_payload: dict = field(default_factory=dict)


@dataclass(frozen=True)
class GatewayStatusMapping:
    """Neutral status mapping a future adapter must normalize to."""

    provider_payment_id: str | None
    raw_status: str
    normalized_status: str


@dataclass(frozen=True)
class GatewayWebhookDecision:
    """Neutral webhook decision a future COM-009 handler must enforce.

    ``accept`` stays False unless ALL of these hold: signature verified,
    provider reference resolves to exactly one server-side payment,
    amount/currency/order identity match the record, and the event has not
    been processed before. Logging must exclude raw credentials/signatures.
    """

    accept: bool
    reason: str
    payment_reference: str | None = None
    provider_payment_id: str | None = None
    idempotency_key: str | None = None


def gopay_access_status() -> str:
    """GoPay / GoPay Merchant programmatic access state.

    No validated contract/API exists in this repo, so this is always
    ACCESS NOT VERIFIED. Kept as a function so docs/tests assert one
    canonical string instead of drifting prose.
    """

    return GATEWAY_ACCESS_NOT_VERIFIED


def klikqris_sandbox_status() -> str:
    """KlikQRIS sandbox state for the dev-spike fallback.

    Sandbox docs may be consulted out-of-repo, but no sandbox credential
    is bundled/read here, so sandbox access is also NOT VERIFIED from the
    repo's perspective.
    """

    return GATEWAY_ACCESS_NOT_VERIFIED


def normalize_gateway_status(raw_status: str) -> str:
    """Normalize a provider raw status into the CommercePayment contract.

    Unknown values fail closed to ``UNKNOWN`` instead of mapping to PAID.
    """

    normalized = (raw_status or "").strip().upper()
    if normalized in {"INITIATED", "PENDING", "PAID", "FAILED", "CANCELLED", "EXPIRED"}:
        return normalized
    return "UNKNOWN"


def decide_sandbox_webhook(
    *,
    signature_valid: bool,
    reference_matches_record: bool,
    amount_matches_record: bool,
    already_processed: bool,
    payment_reference: str | None = None,
    provider_payment_id: str | None = None,
    idempotency_key: str | None = None,
) -> GatewayWebhookDecision:
    """Fail-closed sandbox webhook decision helper (no I/O, no secrets)."""

    if not signature_valid:
        return GatewayWebhookDecision(
            accept=False,
            reason="invalid-signature",
            payment_reference=payment_reference,
            provider_payment_id=provider_payment_id,
            idempotency_key=idempotency_key,
        )
    if already_processed:
        return GatewayWebhookDecision(
            accept=False,
            reason="duplicate-event",
            payment_reference=payment_reference,
            provider_payment_id=provider_payment_id,
            idempotency_key=idempotency_key,
        )
    if not reference_matches_record:
        return GatewayWebhookDecision(
            accept=False,
            reason="unknown-reference",
            payment_reference=payment_reference,
            provider_payment_id=provider_payment_id,
            idempotency_key=idempotency_key,
        )
    if not amount_matches_record:
        return GatewayWebhookDecision(
            accept=False,
            reason="amount-mismatch",
            payment_reference=payment_reference,
            provider_payment_id=provider_payment_id,
            idempotency_key=idempotency_key,
        )
    return GatewayWebhookDecision(
        accept=True,
        reason="verified",
        payment_reference=payment_reference,
        provider_payment_id=provider_payment_id,
        idempotency_key=idempotency_key,
    )
