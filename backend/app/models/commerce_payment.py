import enum
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    JSON,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class CommercePaymentStatus(str, enum.Enum):
    INITIATED = "INITIATED"
    PENDING = "PENDING"
    PAID = "PAID"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


#: Payment states that occupy the single-active-payment slot of an order.
ACTIVE_PAYMENT_STATUSES = (
    CommercePaymentStatus.INITIATED,
    CommercePaymentStatus.PENDING,
)

#: Stored provider_code when no provider has been attached yet (P05 keeps
#: provider attach optional; INITIATED rows exist without a provider).
UNASSIGNED_PROVIDER_CODE = "UNASSIGNED"

# Integer IDR money: amounts must stay positive and within a sane bound.
# No float anywhere in the commerce domain.
_MONEY_UPPER_BOUND = 10**15


class CommercePayment(Base):
    """Platform-commerce payment attempt (abstraction V1).

    Strictly separate from Payment Bot VIP transactions: the ONLY foreign
    key is CommerceOrder. Amount/currency are copied server-side from the
    order — never accepted from client input.

    P05 deliberately stops at prepare: INITIATED (created) with an optional
    INITIATED -> PENDING provider attach. There is NO transition to PAID,
    NO webhook, and NO production provider in this slice. PAID/FAILED/
    CANCELLED/EXPIRED enum members exist so later verified flows share one
    status contract — no P05 code path sets them.
    """

    __tablename__ = "commerce_payments"

    __table_args__ = (
        UniqueConstraint(
            "id",
            "order_id",
            name="uq_commerce_payments_id_order",
        ),
        CheckConstraint(
            "amount > 0",
            name="ck_commerce_payments_amount_positive",
        ),
        CheckConstraint(
            f"amount <= {_MONEY_UPPER_BOUND}",
            name="ck_commerce_payments_amount_bound",
        ),
        # Backstop for the max-one-ACTIVE-payment-per-order rule. The
        # application check in commerce_payment_service is the primary
        # enforcement (portable across SQLite/PostgreSQL); this partial
        # unique index makes concurrent prepares fail closed on PostgreSQL.
        Index(
            "ux_commerce_payments_one_active_per_order",
            "order_id",
            unique=True,
            postgresql_where=text("status IN ('INITIATED', 'PENDING')"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    payment_reference: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False, index=True
    )
    order_id: Mapped[int] = mapped_column(
        ForeignKey("commerce_orders.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    request_id: Mapped[str] = mapped_column(
        String(128), unique=True, nullable=False, index=True
    )
    provider_code: Mapped[str] = mapped_column(
        String(64), nullable=False, default=UNASSIGNED_PROVIDER_CODE
    )
    provider_payment_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True
    )
    checkout_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    qr_payload: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    payable_amount: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )
    provider_payload: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, default="IDR", server_default="IDR"
    )
    status: Mapped[CommercePaymentStatus] = mapped_column(
        Enum(CommercePaymentStatus, name="commerce_payment_status"),
        nullable=False,
        default=CommercePaymentStatus.INITIATED,
        server_default="INITIATED",
        index=True,
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    paid_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
