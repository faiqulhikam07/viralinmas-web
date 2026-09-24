import enum
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class CommerceOrderStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    AWAITING_PAYMENT = "AWAITING_PAYMENT"
    PAID = "PAID"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


# Integer IDR money: amounts must stay positive and within a sane bound.
# No float anywhere in the commerce domain.
_MONEY_UPPER_BOUND = 10**15


class CommerceOrder(Base):
    """Platform-commerce order (identity/data foundation V1).

    Strictly separate from Payment Bot VIP transactions: references
    Customer + catalog entities only, never Payment Bot `users`,
    `PaymentTransaction`, or `TransactionItem`. PAID/EXPIRED are reserved
    for future verified payment/expiry flows — no admin endpoint sets them.
    """

    __tablename__ = "commerce_orders"

    __table_args__ = (
        UniqueConstraint(
            "id",
            "customer_id",
            name="uq_commerce_orders_id_customer",
        ),
        CheckConstraint(
            "subtotal_amount > 0",
            name="ck_commerce_orders_subtotal_positive",
        ),
        CheckConstraint(
            "total_amount > 0",
            name="ck_commerce_orders_total_positive",
        ),
        CheckConstraint(
            f"subtotal_amount <= {_MONEY_UPPER_BOUND}",
            name="ck_commerce_orders_subtotal_bound",
        ),
        CheckConstraint(
            f"total_amount <= {_MONEY_UPPER_BOUND}",
            name="ck_commerce_orders_total_bound",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_reference: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False, index=True
    )
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    status: Mapped[CommerceOrderStatus] = mapped_column(
        Enum(CommerceOrderStatus, name="commerce_order_status"),
        nullable=False,
        default=CommerceOrderStatus.DRAFT,
        server_default="DRAFT",
        index=True,
    )
    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, default="IDR", server_default="IDR"
    )
    subtotal_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    total_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    request_id: Mapped[str] = mapped_column(
        String(128), unique=True, nullable=False, index=True
    )
    submitted_at: Mapped[datetime | None] = mapped_column(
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


class CommerceOrderItem(Base):
    """Immutable commercial snapshot of one order line.

    Stable catalog references (ids + slugs) plus name/type snapshots, so a
    historical order keeps its financial meaning when marketing names change.
    Items become immutable once the order leaves DRAFT.
    """

    __tablename__ = "commerce_order_items"

    __table_args__ = (
        UniqueConstraint(
            "id",
            "order_id",
            name="uq_commerce_order_items_id_order",
        ),
        UniqueConstraint(
            "id",
            "product_id",
            "plan_id",
            "offer_id",
            name="uq_commerce_order_items_id_product_plan_offer",
        ),
        CheckConstraint("quantity > 0", name="ck_commerce_order_items_qty_positive"),
        CheckConstraint(
            "quantity <= 10000", name="ck_commerce_order_items_qty_bound"
        ),
        CheckConstraint(
            "unit_amount > 0", name="ck_commerce_order_items_unit_positive"
        ),
        CheckConstraint(
            "line_total > 0", name="ck_commerce_order_items_line_positive"
        ),
        CheckConstraint(
            f"unit_amount <= {_MONEY_UPPER_BOUND}",
            name="ck_commerce_order_items_unit_bound",
        ),
        CheckConstraint(
            f"line_total <= {_MONEY_UPPER_BOUND}",
            name="ck_commerce_order_items_line_bound",
        ),
        CheckConstraint(
            "duration_days IS NULL OR duration_days BETWEEN 1 AND 3650",
            name="ck_commerce_order_items_duration_days",
        ),
        CheckConstraint(
            "LOWER(offer_type) <> 'source' OR duration_days IS NULL",
            name="ck_commerce_order_items_source_duration_null",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("commerce_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    plan_id: Mapped[int] = mapped_column(
        ForeignKey("product_plans.id", ondelete="RESTRICT"), nullable=False
    )
    offer_id: Mapped[int] = mapped_column(
        ForeignKey("product_offers.id", ondelete="RESTRICT"), nullable=False
    )
    product_slug: Mapped[str] = mapped_column(String(100), nullable=False)
    plan_slug: Mapped[str] = mapped_column(String(100), nullable=False)
    offer_slug: Mapped[str] = mapped_column(String(140), nullable=False)
    product_name: Mapped[str] = mapped_column(String(120), nullable=False)
    plan_name: Mapped[str] = mapped_column(String(120), nullable=False)
    offer_name: Mapped[str] = mapped_column(String(160), nullable=False)
    offer_type: Mapped[str] = mapped_column(String(20), nullable=False)
    duration_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    line_total: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
