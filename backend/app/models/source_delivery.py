import enum
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class CommercePurchaseStatus(str, enum.Enum):
    PAID = "PAID"


class SourceEntitlementType(str, enum.Enum):
    SOURCE_CODE = "SOURCE_CODE"


class SourceEntitlementStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"


class SourceArtifactReleaseStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    RETIRED = "RETIRED"


class CommercePurchase(Base):
    """Canonical paid purchase derived from one immutable order item."""

    __tablename__ = "commerce_purchases"

    __table_args__ = (
        UniqueConstraint(
            "id",
            "customer_id",
            name="uq_commerce_purchases_id_customer",
        ),
        UniqueConstraint(
            "id",
            "order_id",
            "product_id",
            "plan_id",
            "offer_id",
            name="uq_commerce_purchases_id_commerce_identity",
        ),
        ForeignKeyConstraint(
            ["order_id", "customer_id"],
            ["commerce_orders.id", "commerce_orders.customer_id"],
            name="fk_commerce_purchases_order_customer",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["order_item_id", "order_id"],
            ["commerce_order_items.id", "commerce_order_items.order_id"],
            name="fk_commerce_purchases_item_order",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["payment_id", "order_id"],
            ["commerce_payments.id", "commerce_payments.order_id"],
            name="fk_commerce_purchases_payment_order",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["order_item_id", "product_id", "plan_id", "offer_id"],
            [
                "commerce_order_items.id",
                "commerce_order_items.product_id",
                "commerce_order_items.plan_id",
                "commerce_order_items.offer_id",
            ],
            name="fk_commerce_purchases_item_catalog",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    purchase_reference: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False, index=True
    )
    customer_id: Mapped[int] = mapped_column(
        Integer, nullable=False, index=True
    )
    order_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )
    order_item_id: Mapped[int] = mapped_column(
        Integer,
        unique=True,
        nullable=False,
        index=True,
    )
    payment_id: Mapped[int] = mapped_column(
        Integer,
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
    status: Mapped[CommercePurchaseStatus] = mapped_column(
        Enum(CommercePurchaseStatus, name="commerce_purchase_status"),
        nullable=False,
        default=CommercePurchaseStatus.PAID,
        server_default="PAID",
    )
    purchased_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class SourceDeliveryEntitlement(Base):
    """Customer-owned SOURCE_CODE delivery right; no artifact bytes live here."""

    __tablename__ = "source_delivery_entitlements"

    __table_args__ = (
        UniqueConstraint(
            "id",
            "product_id",
            "plan_id",
            name="uq_source_delivery_entitlements_id_product_plan",
        ),
        ForeignKeyConstraint(
            ["purchase_id", "customer_id"],
            ["commerce_purchases.id", "commerce_purchases.customer_id"],
            name="fk_source_delivery_entitlements_purchase_customer",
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
            name="fk_source_delivery_entitlements_purchase_identity",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entitlement_reference: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False, index=True
    )
    purchase_id: Mapped[int] = mapped_column(
        Integer,
        unique=True,
        nullable=False,
        index=True,
    )
    customer_id: Mapped[int] = mapped_column(
        Integer, nullable=False, index=True
    )
    order_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )
    product_id: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    plan_id: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    offer_id: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    entitlement_type: Mapped[SourceEntitlementType] = mapped_column(
        Enum(SourceEntitlementType, name="source_entitlement_type"),
        nullable=False,
        default=SourceEntitlementType.SOURCE_CODE,
        server_default="SOURCE_CODE",
    )
    status: Mapped[SourceEntitlementStatus] = mapped_column(
        Enum(SourceEntitlementStatus, name="source_entitlement_status"),
        nullable=False,
        default=SourceEntitlementStatus.ACTIVE,
        server_default="ACTIVE",
        index=True,
    )
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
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


class SourceArtifactRelease(Base):
    """Sanitized logical artifact metadata, never a filesystem path or ZIP."""

    __tablename__ = "source_artifact_releases"
    __table_args__ = (
        UniqueConstraint(
            "product_id",
            "plan_id",
            "version",
            name="uq_source_artifact_releases_product_plan_version",
        ),
        UniqueConstraint(
            "id",
            "product_id",
            "plan_id",
            name="uq_source_artifact_releases_id_product_plan",
        ),
        CheckConstraint(
            "artifact_reference NOT LIKE '%/%'",
            name="ck_source_artifact_releases_reference_no_slash",
        ),
        CheckConstraint(
            "artifact_reference NOT LIKE '%..%'",
            name="ck_source_artifact_releases_reference_no_dotdot",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    release_reference: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    plan_id: Mapped[int] = mapped_column(
        ForeignKey("product_plans.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_reference: Mapped[str] = mapped_column(
        String(160), unique=True, nullable=False, index=True
    )
    checksum_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[SourceArtifactReleaseStatus] = mapped_column(
        Enum(SourceArtifactReleaseStatus, name="source_artifact_release_status"),
        nullable=False,
        default=SourceArtifactReleaseStatus.ACTIVE,
        server_default="ACTIVE",
        index=True,
    )
    released_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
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


class SourceDeliveryEntitlementRelease(Base):
    """Explicit version grant; future releases are never granted implicitly."""

    __tablename__ = "source_delivery_entitlement_releases"
    __table_args__ = (
        UniqueConstraint(
            "entitlement_id",
            "release_id",
            name="uq_source_delivery_entitlement_release",
        ),
        ForeignKeyConstraint(
            ["entitlement_id", "product_id", "plan_id"],
            [
                "source_delivery_entitlements.id",
                "source_delivery_entitlements.product_id",
                "source_delivery_entitlements.plan_id",
            ],
            name="fk_source_delivery_grants_entitlement_product_plan",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["release_id", "product_id", "plan_id"],
            [
                "source_artifact_releases.id",
                "source_artifact_releases.product_id",
                "source_artifact_releases.plan_id",
            ],
            name="fk_source_delivery_grants_release_product_plan",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entitlement_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )
    release_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )
    product_id: Mapped[int] = mapped_column(Integer, nullable=False)
    plan_id: Mapped[int] = mapped_column(Integer, nullable=False)
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
