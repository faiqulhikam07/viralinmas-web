import enum
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class RentalEntitlementStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"


class RentalEntitlement(Base):
    """Time-bounded RENTAL right; provisioning is a separate future boundary."""

    __tablename__ = "rental_entitlements"
    __table_args__ = (
        UniqueConstraint(
            "purchase_id",
            name="uq_rental_entitlements_purchase",
        ),
        UniqueConstraint(
            "id",
            "customer_id",
            name="uq_rental_entitlements_id_customer",
        ),
        UniqueConstraint(
            "id",
            "customer_id",
            "product_id",
            "plan_id",
            "offer_id",
            name="uq_rental_entitlements_id_identity",
        ),
        ForeignKeyConstraint(
            ["purchase_id", "customer_id"],
            ["commerce_purchases.id", "commerce_purchases.customer_id"],
            name="fk_rental_entitlements_purchase_customer",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["purchase_id", "order_id", "product_id", "plan_id", "offer_id"],
            [
                "commerce_purchases.id",
                "commerce_purchases.order_id",
                "commerce_purchases.product_id",
                "commerce_purchases.plan_id",
                "commerce_purchases.offer_id",
            ],
            name="fk_rental_entitlements_purchase_identity",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "duration_days BETWEEN 1 AND 3650",
            name="ck_rental_entitlements_duration_days",
        ),
        CheckConstraint(
            "expires_at > starts_at",
            name="ck_rental_entitlements_expiry_after_start",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entitlement_reference: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False, index=True
    )
    purchase_id: Mapped[int] = mapped_column(
        Integer, nullable=False, index=True
    )
    customer_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    order_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(Integer, nullable=False)
    plan_id: Mapped[int] = mapped_column(Integer, nullable=False)
    offer_id: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_days: Mapped[int] = mapped_column(Integer, nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[RentalEntitlementStatus] = mapped_column(
        Enum(RentalEntitlementStatus, name="rental_entitlement_status"),
        nullable=False,
        default=RentalEntitlementStatus.ACTIVE,
        server_default="ACTIVE",
        index=True,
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
