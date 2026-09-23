import enum
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class CommercePaymentWebhookOutcome(str, enum.Enum):
    """What a verified provider notification did to the canonical payment."""

    #: Canonical transition applied (currently only SUCCESS -> PAID).
    APPLIED = "APPLIED"
    #: Verified + recorded, but no canonical transition (documented provider
    #: status without a canonical representation, or a terminal payment).
    RECORDED = "RECORDED"
    #: Verified, canonical state already matched — intentionally a no-op.
    NOOP = "NOOP"


#: Integer IDR money: the audit copy must stay positive and bounded, exactly
#: like ``commerce_payments.amount``. No float anywhere in the commerce domain.
_MONEY_UPPER_BOUND = 10**15


class CommercePaymentWebhookEvent(Base):
    """Durable record of one verified provider notification (COM-009).

    Two jobs:

    1. **Idempotency.** ``(provider_code, provider_event_id)`` is unique, so
       the same provider event identity can be stored exactly once — a
       duplicate delivery loses the insert race and becomes a no-op instead
       of a second state transition.
    2. **Audit evidence.** Safe metadata only: the provider event identity,
       the provider-declared reference/amount/status, a SHA-256 digest of the
       raw body, and the request/transaction timestamps.

    Deliberately NOT stored: the Secret Key, the raw ``Signature`` header,
    any credential, and the raw notification body (it may carry customer
    PII such as name/email/phone).
    """

    __tablename__ = "commerce_payment_webhook_events"

    __table_args__ = (
        CheckConstraint(
            "amount > 0",
            name="ck_commerce_payment_webhook_events_amount_positive",
        ),
        CheckConstraint(
            f"amount <= {_MONEY_UPPER_BOUND}",
            name="ck_commerce_payment_webhook_events_amount_bound",
        ),
        # Provider event identity (DOKU ``Request-Id``) is the dedupe key.
        # Concurrency-safe: a duplicate delivery fails closed on this index.
        Index(
            "ux_commerce_payment_webhook_events_provider_event",
            "provider_code",
            "provider_event_id",
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider_code: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_event_id: Mapped[str] = mapped_column(String(128), nullable=False)
    payment_id: Mapped[int] = mapped_column(
        ForeignKey("commerce_payments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    payment_reference: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )
    #: Provider-declared invoice/reference exactly as received (equals
    #: ``payment_reference`` only after the identity checks passed).
    invoice_number: Mapped[str] = mapped_column(String(64), nullable=False)
    #: Provider status as received, upper-cased verbatim (never normalized).
    raw_status: Mapped[str] = mapped_column(String(32), nullable=False)
    #: Neutral normalized status (or UNKNOWN/UNMAPPED when not actionable).
    normalized_status: Mapped[str] = mapped_column(String(32), nullable=False)
    outcome: Mapped[CommercePaymentWebhookOutcome] = mapped_column(
        Enum(
            CommercePaymentWebhookOutcome,
            name="commerce_payment_webhook_outcome",
        ),
        nullable=False,
    )
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: Only set when the provider declared a currency; DOKU's documented
    #: notification body has no currency field.
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    #: SHA-256 hex of the raw request body (tamper/duplicate diagnostics).
    payload_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    #: Authenticated ``Request-Timestamp`` header value (audit only; retries up
    #: to 12h are documented, so this is never used as a freshness gate).
    request_timestamp: Mapped[str | None] = mapped_column(String(32), nullable=True)
    #: Provider ``transaction.date`` value (audit evidence, no clock trust).
    transaction_date: Mapped[str | None] = mapped_column(String(64), nullable=True)
    service_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    channel_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    applied_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
