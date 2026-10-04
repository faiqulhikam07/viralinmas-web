"""Provider-neutral commerce payment webhook decision + transition service.

Layer position (COM-009)::

    provider parser/verifier (e.g. doku_checkout_notification)
            |
            v
    THIS MODULE  — neutral event -> neutral decision -> durable record
            |
            v
    CommercePayment canonical transition

Nothing provider-specific lives here: the provider boundary hands over an
already-normalized :class:`ProviderWebhookEvent`, and this module never
parses a provider payload, header, or signature.

Security invariants enforced here:

- fail closed: an unknown reference, provider mismatch, reference mismatch,
  amount mismatch, or currency mismatch rejects the notification with **no**
  payment mutation and **no** stored event;
- ``PAID`` is only reachable from an ACTIVE (INITIATED/PENDING) payment whose
  attached provider identity matches the notification exactly;
- terminal states (``PAID``/``FAILED``/``CANCELLED``/``EXPIRED``) are never
  downgraded or resurrected by a later notification;
- idempotency is durable and database-backed: ``(provider_code,
  provider_event_id)`` is unique, so the same provider event can produce at
  most one state transition, even under concurrent duplicate delivery;
- only safe audit metadata is persisted (no secret, no credential, no raw
  ``Signature`` header, no raw body).
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    ACTIVE_PAYMENT_STATUSES,
    CommercePayment,
    CommercePaymentStatus,
    CommercePaymentWebhookEvent,
    CommercePaymentWebhookOutcome,
)
from app.services.commerce_entitlement_service import (
    materialize_paid_commerce_entitlements,
)
from app.services.commerce_order_payment_sync_service import (
    OrderPaymentSyncConflictError,
    synchronize_order_from_verified_payment,
)


class ProviderWebhookReason(str, enum.Enum):
    """Closed reason vocabulary shared by the provider and neutral layers."""

    SIGNATURE_INVALID = "invalid-signature"
    BODY_TOO_LARGE = "body-too-large"
    MALFORMED = "malformed-notification"
    UNKNOWN_REFERENCE = "unknown-reference"
    PROVIDER_MISMATCH = "provider-mismatch"
    REFERENCE_MISMATCH = "reference-mismatch"
    AMOUNT_MISMATCH = "amount-mismatch"
    CURRENCY_MISMATCH = "currency-mismatch"
    DUPLICATE_CONFLICT = "duplicate-event-conflict"
    UNSUPPORTED_PROVIDER = "unsupported-provider"
    DUPLICATE = "duplicate-event"
    APPLIED = "paid-transition-applied"
    RECORDED = "recorded-no-transition"
    NOOP = "no-transition-needed"


#: Fixed HTTP acknowledgement/rejection mapping. Every accepted outcome is a
#: 2xx, which is exactly what DOKU's retry contract requires to stop retrying.
REASON_HTTP_STATUS: dict[ProviderWebhookReason, int] = {
    ProviderWebhookReason.SIGNATURE_INVALID: 401,
    ProviderWebhookReason.BODY_TOO_LARGE: 413,
    ProviderWebhookReason.MALFORMED: 400,
    ProviderWebhookReason.UNKNOWN_REFERENCE: 404,
    ProviderWebhookReason.PROVIDER_MISMATCH: 400,
    ProviderWebhookReason.REFERENCE_MISMATCH: 400,
    ProviderWebhookReason.AMOUNT_MISMATCH: 400,
    ProviderWebhookReason.CURRENCY_MISMATCH: 400,
    ProviderWebhookReason.DUPLICATE_CONFLICT: 409,
    ProviderWebhookReason.UNSUPPORTED_PROVIDER: 400,
    ProviderWebhookReason.DUPLICATE: 200,
    ProviderWebhookReason.APPLIED: 200,
    ProviderWebhookReason.RECORDED: 200,
    ProviderWebhookReason.NOOP: 200,
}

#: Neutral normalized statuses a provider parser may emit.
NEUTRAL_PAID = "PAID"
NEUTRAL_PENDING = "PENDING"
NEUTRAL_FAILED = "FAILED"
NEUTRAL_EXPIRED = "EXPIRED"
#: Provider-documented status with no canonical CommercePayment representation
#: (e.g. DOKU ``REFUNDED`` / ``VOIDED``). Recorded, never applied.
NEUTRAL_UNMAPPED = "UNMAPPED"
#: Not a documented provider status at all -> fail closed.
NEUTRAL_UNKNOWN = "UNKNOWN"

NEUTRAL_WEBHOOK_STATUSES = frozenset(
    {
        NEUTRAL_PAID,
        NEUTRAL_PENDING,
        NEUTRAL_FAILED,
        NEUTRAL_EXPIRED,
        NEUTRAL_UNMAPPED,
        NEUTRAL_UNKNOWN,
    }
)

#: Provider codes allowed to drive this webhook path. Keep in sync when a new
#: adapter grows a verified notification contract (KlikQRIS MY PG: verified).
SUPPORTED_WEBHOOK_PROVIDER_CODES = frozenset(
    {"DOKU_CHECKOUT_SANDBOX", "KLIKQRIS_MYPG_SANDBOX"}
)

#: Neutral outcomes that may (only after every identity check passed) mutate a
#: canonical payment. COM-009 V1 is intentionally this narrow.
APPLICABLE_STATUSES = frozenset({NEUTRAL_PAID})

#: Provider-specific additional transitions: KlikQRIS MY PG documents
#: EXPIRED as authoritative for PENDING/INITIATED transactions.
PROVIDER_EXPIRED_APPLICABLE = frozenset({NEUTRAL_EXPIRED})


@dataclass(frozen=True)
class ProviderWebhookEvent:
    """Normalized, signature-verified provider notification.

    ``amount`` is provider-declared evidence that must equal the server-side
    payment amount before anything is recorded; ``currency`` is ``None``
    whenever the provider does not declare one (the DOKU notification body has
    no documented currency field).
    """

    provider_code: str
    provider_event_id: str
    provider_reference: str
    status: str
    amount: int | None
    #: Provider status verbatim (upper-cased), e.g. DOKU ``REFUNDED``. Kept
    #: separate from ``status`` so the audit record shows what the provider
    #: actually said even when it has no canonical representation.
    raw_status: str | None = None
    currency: str | None = None
    provider_timestamp: str | None = None
    occurred_at: str | None = None
    service_id: str | None = None
    channel_id: str | None = None
    payload_digest: str | None = None


def event_raw_status(event: ProviderWebhookEvent) -> str:
    """Provider-declared status exactly as received (upper-cased)."""
    source = event.raw_status if event.raw_status is not None else event.status
    return (source or "").strip().upper()


@dataclass(frozen=True)
class WebhookProcessingResult:
    accepted: bool
    reason: ProviderWebhookReason
    payment_reference: str | None = None
    event_id: int | None = None

    @property
    def http_status(self) -> int:
        return REASON_HTTP_STATUS[self.reason]


def _reject(
    reason: ProviderWebhookReason, *, payment_reference: str | None = None
) -> WebhookProcessingResult:
    return WebhookProcessingResult(
        accepted=False, reason=reason, payment_reference=payment_reference
    )


def normalize_webhook_status(status: str | None) -> str:
    """Fail closed for anything outside the neutral vocabulary."""
    normalized = (status or "").strip().upper()
    if normalized in NEUTRAL_WEBHOOK_STATUSES:
        return normalized
    return NEUTRAL_UNKNOWN


def _payment_locked(
    db: Session, payment_reference: str
) -> CommercePayment | None:
    """Resolve the single payment for a provider reference, taking a row lock.

    ``payment_reference`` carries a unique index, so "exactly one or none" is
    a schema guarantee, not an application convention. ``FOR UPDATE`` (a no-op
    on SQLite) serializes concurrent notifications for the same payment on
    PostgreSQL so a duplicate delivery cannot interleave with a transition.

    ``populate_existing`` is required for correctness: PostgreSQL returns the
    *committed latest* row after the lock wait, but the ORM otherwise keeps an
    already-loaded instance untouched — a session that touched this payment
    earlier would then decide from a stale status, apply a second transition,
    or (worse) miss a terminal state committed by the winner. The transition
    decision must always follow the authoritative row.
    """
    return db.scalar(
        select(CommercePayment)
        .where(CommercePayment.payment_reference == payment_reference)
        .execution_options(populate_existing=True)
        .with_for_update()
    )


def _existing_event(
    db: Session, *, provider_code: str, provider_event_id: str
) -> CommercePaymentWebhookEvent | None:
    return db.scalar(
        select(CommercePaymentWebhookEvent).where(
            CommercePaymentWebhookEvent.provider_code == provider_code,
            CommercePaymentWebhookEvent.provider_event_id == provider_event_id,
        )
    )


def _duplicate_result(
    db: Session,
    *,
    event: ProviderWebhookEvent,
    payment: CommercePayment,
) -> WebhookProcessingResult:
    """Classify a re-delivered provider event identity.

    A true duplicate (same identity, same payment, same declared status) is
    acknowledged without side effects. Any other reuse of one provider event
    identity — different invoice, payment, or status — is a conflict: it means
    the delivery is not the event we already recorded, so nothing is mutated.
    """
    recorded = _existing_event(
        db,
        provider_code=event.provider_code,
        provider_event_id=event.provider_event_id,
    )
    if recorded is None:
        return _reject(ProviderWebhookReason.DUPLICATE_CONFLICT)
    if (
        recorded.payment_id == payment.id
        and recorded.invoice_number == event.provider_reference
        and recorded.raw_status == event_raw_status(event)
    ):
        return WebhookProcessingResult(
            accepted=True,
            reason=ProviderWebhookReason.DUPLICATE,
            payment_reference=payment.payment_reference,
            event_id=recorded.id,
        )
    return _reject(
        ProviderWebhookReason.DUPLICATE_CONFLICT,
        payment_reference=payment.payment_reference,
    )


def _decide_transition(
    payment: CommercePayment,
    *,
    normalized_status: str,
    provider_code: str,
) -> tuple[CommercePaymentWebhookOutcome, ProviderWebhookReason]:
    """Canonical transition decision for an already fully verified event.

    COM-009 V1 applies exactly one transition: verified ``PAID`` on an
    ACTIVE payment.  KlikQRIS MY PG additionally applies ``EXPIRED``
    (PENDING/INITIATED -> EXPIRED) because the MY PG contract documents
    EXPIRED as authoritative.  DOKU retains record-only for EXPIRED.
    Every other documented status is recorded only.  Terminal states
    are never downgraded or resurrected.
    """
    applicable = APPLICABLE_STATUSES
    if provider_code == "KLIKQRIS_MYPG_SANDBOX":
        applicable = applicable | PROVIDER_EXPIRED_APPLICABLE
    if normalized_status not in applicable:
        return CommercePaymentWebhookOutcome.RECORDED, ProviderWebhookReason.RECORDED
    if payment.status is CommercePaymentStatus.PAID:
        return CommercePaymentWebhookOutcome.NOOP, ProviderWebhookReason.NOOP
    if payment.status not in ACTIVE_PAYMENT_STATUSES:
        # Terminal FAILED/CANCELLED/EXPIRED: never resurrect, never downgrade.
        return CommercePaymentWebhookOutcome.RECORDED, ProviderWebhookReason.RECORDED
    return CommercePaymentWebhookOutcome.APPLIED, ProviderWebhookReason.APPLIED


def process_provider_webhook(
    db: Session,
    *,
    event: ProviderWebhookEvent,
    now_factory: Callable[[], datetime] | None = None,
) -> WebhookProcessingResult:
    """Verify-identity + record + transition one already-authenticated event.

    The caller (provider layer) has already verified authenticity. This
    function is the last gate before a canonical payment transition and it
    fails closed on every mismatch.
    """
    now = (now_factory or (lambda: datetime.now(timezone.utc)))()

    provider_code = (event.provider_code or "").strip()
    provider_event_id = (event.provider_event_id or "").strip()
    provider_reference = (event.provider_reference or "").strip()
    if not provider_code or not provider_event_id or not provider_reference:
        return _reject(ProviderWebhookReason.MALFORMED)
    if provider_code not in SUPPORTED_WEBHOOK_PROVIDER_CODES:
        return _reject(ProviderWebhookReason.UNSUPPORTED_PROVIDER)
    if len(provider_event_id) > 128 or len(provider_reference) > 64:
        return _reject(ProviderWebhookReason.MALFORMED)

    normalized_status = normalize_webhook_status(event.status)

    payment = _payment_locked(db, provider_reference)
    if payment is None:
        return _reject(ProviderWebhookReason.UNKNOWN_REFERENCE)

    # 1. The payment must belong to the provider that signed the notification.
    if (payment.provider_code or "") != provider_code:
        return _reject(
            ProviderWebhookReason.PROVIDER_MISMATCH,
            payment_reference=payment.payment_reference,
        )
    # 2. The attached provider identity must equal the declared reference.
    if (payment.provider_payment_id or "") != provider_reference:
        return _reject(
            ProviderWebhookReason.REFERENCE_MISMATCH,
            payment_reference=payment.payment_reference,
        )
    # 3. Money must match the server-side record exactly (integer IDR).
    if event.amount is None or int(event.amount) != int(payment.amount):
        return _reject(
            ProviderWebhookReason.AMOUNT_MISMATCH,
            payment_reference=payment.payment_reference,
        )
    # 4. Currency, when the provider declares one, must match canonically.
    if event.currency is not None:
        declared = str(event.currency).strip().upper()
        if declared and declared != (payment.currency or "").strip().upper():
            return _reject(
                ProviderWebhookReason.CURRENCY_MISMATCH,
                payment_reference=payment.payment_reference,
            )

    # Idempotency: a re-delivered event identity is settled before any write.
    recorded = _existing_event(
        db,
        provider_code=provider_code,
        provider_event_id=provider_event_id,
    )
    if recorded is not None:
        db.rollback()
        return _duplicate_result(db, event=event, payment=payment)

    outcome, reason = _decide_transition(
        payment,
        normalized_status=normalized_status,
        provider_code=provider_code,
    )

    row = CommercePaymentWebhookEvent(
        provider_code=provider_code,
        provider_event_id=provider_event_id,
        payment_id=payment.id,
        payment_reference=payment.payment_reference,
        invoice_number=provider_reference,
        raw_status=event_raw_status(event),
        normalized_status=normalized_status,
        outcome=outcome,
        amount=int(payment.amount),
        currency=(
            str(event.currency).strip().upper() if event.currency is not None else None
        ),
        payload_digest=event.payload_digest or "",
        request_timestamp=event.provider_timestamp,
        transaction_date=event.occurred_at,
        service_id=event.service_id,
        channel_id=event.channel_id,
    )
    db.add(row)
    try:
        db.flush()
    except IntegrityError:
        # Lost a concurrent duplicate race: the winner already recorded this
        # provider event identity, so this delivery must not transition again.
        db.rollback()
        payment = _payment_locked(db, provider_reference)
        if payment is None:
            return _reject(ProviderWebhookReason.UNKNOWN_REFERENCE)
        return _duplicate_result(db, event=event, payment=payment)

    if outcome is CommercePaymentWebhookOutcome.APPLIED:
        if normalized_status == NEUTRAL_PAID:
            payment.status = CommercePaymentStatus.PAID
            payment.paid_at = now
        elif normalized_status == NEUTRAL_EXPIRED:
            payment.status = CommercePaymentStatus.EXPIRED
            payment.expires_at = payment.expires_at or now
        row.applied_at = now
        db.flush()

    if normalized_status == NEUTRAL_PAID and payment.status is CommercePaymentStatus.PAID:
        try:
            order, _ = synchronize_order_from_verified_payment(db, payment=payment)
            # Provider-neutral post-purchase materialization only. Artifact
            # bytes are never distributed from the webhook path.
            materialize_paid_commerce_entitlements(db, order=order)
        except OrderPaymentSyncConflictError:
            # A terminal/non-payable order must never be resurrected. The
            # verified event remains recorded, while the order stays intact.
            pass

    db.commit()
    db.refresh(row)
    return WebhookProcessingResult(
        accepted=True,
        reason=reason,
        payment_reference=payment.payment_reference,
        event_id=row.id,
    )
