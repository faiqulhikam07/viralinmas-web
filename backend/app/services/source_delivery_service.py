import re
from datetime import datetime
from hashlib import sha256

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    CommerceOrder,
    CommerceOrderItem,
    CommerceOrderStatus,
    CommercePayment,
    CommercePaymentStatus,
    CommercePurchase,
    CommercePurchaseStatus,
    Product,
    ProductOfferType,
    ProductPlan,
    SourceArtifactRelease,
    SourceArtifactReleaseStatus,
    SourceDeliveryEntitlement,
    SourceDeliveryEntitlementRelease,
    SourceEntitlementStatus,
    SourceEntitlementType,
)


class SourceDeliveryConflictError(Exception):
    pass


class SourceArtifactMetadataError(Exception):
    pass


_ARTIFACT_REFERENCE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,159}$")
_VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_PUBLIC_REFERENCE_RE = re.compile(r"^(?:ENT|REL)-[A-F0-9]{20}$")
_SHA256_RE = re.compile(r"^[a-f0-9]{64}$")


def _stable_reference(prefix: str, value: str) -> str:
    digest = sha256(value.encode("utf-8")).hexdigest().upper()
    return f"{prefix}-{digest[:20]}"


def _enum_value(value: object) -> str:
    return str(getattr(value, "value", value))


def _audit(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: str,
    details: dict,
) -> None:
    db.add(
        AuditLog(
            admin_user_id=None,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            description=f"Commerce source delivery: {action.split('.')[-1]}",
            details=details,
        )
    )


def create_source_artifact_release(
    db: Session,
    *,
    product_id: int,
    plan_id: int,
    version: str,
    artifact_reference: str,
    released_at: datetime,
    checksum_sha256: str | None = None,
    commit: bool = True,
) -> tuple[SourceArtifactRelease, bool]:
    """Register sanitized metadata only; this never reads or stores a ZIP."""
    version = (version or "").strip()
    artifact_reference = (artifact_reference or "").strip()
    checksum = (checksum_sha256 or "").strip().lower() or None

    if not _VERSION_RE.fullmatch(version) or ".." in version:
        raise SourceArtifactMetadataError("Artifact version tidak valid.")
    if (
        not _ARTIFACT_REFERENCE_RE.fullmatch(artifact_reference)
        or ".." in artifact_reference
        or "/" in artifact_reference
        or "\\" in artifact_reference
    ):
        raise SourceArtifactMetadataError("Artifact reference tidak valid.")
    if checksum is not None and not _SHA256_RE.fullmatch(checksum):
        raise SourceArtifactMetadataError("Checksum SHA-256 tidak valid.")
    if released_at.tzinfo is None:
        raise SourceArtifactMetadataError("Release timestamp harus timezone-aware.")

    product = db.get(Product, product_id)
    plan = db.get(ProductPlan, plan_id)
    if product is None or plan is None or plan.product_id != product.id:
        raise SourceArtifactMetadataError("Product/plan artifact tidak valid.")

    existing = db.scalar(
        select(SourceArtifactRelease).where(
            SourceArtifactRelease.product_id == product.id,
            SourceArtifactRelease.plan_id == plan.id,
            SourceArtifactRelease.version == version,
        )
    )
    if existing is not None:
        same = (
            existing.artifact_reference == artifact_reference
            and existing.checksum_sha256 == checksum
            and existing.released_at == released_at
        )
        if not same:
            raise SourceArtifactMetadataError(
                "Version artifact sudah terdaftar dengan metadata berbeda."
            )
        return existing, True

    release = SourceArtifactRelease(
        release_reference=_stable_reference(
            "REL", f"{product.id}:{plan.id}:{version}:{artifact_reference}"
        ),
        product_id=product.id,
        plan_id=plan.id,
        version=version,
        artifact_reference=artifact_reference,
        checksum_sha256=checksum,
        status=SourceArtifactReleaseStatus.ACTIVE,
        released_at=released_at,
    )
    db.add(release)
    if commit:
        db.commit()
        db.refresh(release)
    else:
        db.flush()
    return release, False


def grant_paid_source_entitlements(
    db: Session,
    *,
    order: CommerceOrder,
) -> list[SourceDeliveryEntitlement]:
    """Materialize SOURCE_CODE purchase/entitlement rows from canonical PAID.

    The caller owns the transaction. The locked order, exactly one PAID payment,
    immutable order item, unique order-item purchase, and unique purchase
    entitlement make retries deterministic and concurrent grants idempotent.
    """
    locked_order = db.scalar(
        select(CommerceOrder)
        .where(CommerceOrder.id == order.id)
        .execution_options(populate_existing=True)
        .with_for_update()
    )
    if locked_order is None or locked_order.status is not CommerceOrderStatus.PAID:
        raise SourceDeliveryConflictError("Order belum canonical PAID.")

    paid_payments = list(
        db.scalars(
            select(CommercePayment)
            .where(
                CommercePayment.order_id == locked_order.id,
                CommercePayment.status == CommercePaymentStatus.PAID,
            )
            .order_by(CommercePayment.id)
            .with_for_update()
        ).all()
    )
    if len(paid_payments) != 1:
        raise SourceDeliveryConflictError(
            "Order harus memiliki tepat satu payment canonical PAID."
        )
    payment = paid_payments[0]
    if (
        payment.paid_at is None
        or payment.amount != locked_order.total_amount
        or payment.currency != locked_order.currency
    ):
        raise SourceDeliveryConflictError("Payment PAID tidak cocok dengan order.")

    items = list(
        db.scalars(
            select(CommerceOrderItem)
            .where(CommerceOrderItem.order_id == locked_order.id)
            .order_by(CommerceOrderItem.id)
        ).all()
    )
    granted: list[SourceDeliveryEntitlement] = []

    for item in items:
        if _enum_value(item.offer_type).lower() != ProductOfferType.SOURCE.value:
            continue

        purchase = db.scalar(
            select(CommercePurchase).where(
                CommercePurchase.order_item_id == item.id
            )
        )
        if purchase is None:
            purchase = CommercePurchase(
                purchase_reference=_stable_reference(
                    "PUR", f"{locked_order.order_reference}:{item.id}"
                ),
                customer_id=locked_order.customer_id,
                order_id=locked_order.id,
                order_item_id=item.id,
                payment_id=payment.id,
                product_id=item.product_id,
                plan_id=item.plan_id,
                offer_id=item.offer_id,
                status=CommercePurchaseStatus.PAID,
                purchased_at=payment.paid_at,
            )
            db.add(purchase)
            db.flush()
            _audit(
                db,
                action="commerce.purchase.create",
                resource_type="commerce_purchase",
                resource_id=purchase.purchase_reference,
                details={
                    "customer_id": purchase.customer_id,
                    "order_reference": locked_order.order_reference,
                    "purchase_reference": purchase.purchase_reference,
                    "product_id": purchase.product_id,
                    "plan_id": purchase.plan_id,
                    "offer_id": purchase.offer_id,
                },
            )
        elif (
            purchase.customer_id != locked_order.customer_id
            or purchase.order_id != locked_order.id
            or purchase.payment_id != payment.id
            or purchase.product_id != item.product_id
            or purchase.plan_id != item.plan_id
            or purchase.offer_id != item.offer_id
            or purchase.status is not CommercePurchaseStatus.PAID
        ):
            raise SourceDeliveryConflictError("Purchase existing tidak konsisten.")

        entitlement = db.scalar(
            select(SourceDeliveryEntitlement).where(
                SourceDeliveryEntitlement.purchase_id == purchase.id
            )
        )
        if entitlement is not None:
            granted.append(entitlement)
            continue

        entitlement = SourceDeliveryEntitlement(
            entitlement_reference=_stable_reference(
                "ENT", f"{purchase.purchase_reference}:SOURCE_CODE"
            ),
            purchase_id=purchase.id,
            customer_id=purchase.customer_id,
            order_id=purchase.order_id,
            product_id=purchase.product_id,
            plan_id=purchase.plan_id,
            offer_id=purchase.offer_id,
            entitlement_type=SourceEntitlementType.SOURCE_CODE,
            status=SourceEntitlementStatus.ACTIVE,
            granted_at=payment.paid_at,
        )
        db.add(entitlement)
        db.flush()

        active_releases = list(
            db.scalars(
                select(SourceArtifactRelease)
                .where(
                    SourceArtifactRelease.product_id == purchase.product_id,
                    SourceArtifactRelease.plan_id == purchase.plan_id,
                    SourceArtifactRelease.status
                    == SourceArtifactReleaseStatus.ACTIVE,
                    SourceArtifactRelease.released_at <= payment.paid_at,
                )
                .order_by(SourceArtifactRelease.released_at, SourceArtifactRelease.id)
            ).all()
        )
        for release in active_releases:
            db.add(
                SourceDeliveryEntitlementRelease(
                    entitlement_id=entitlement.id,
                    release_id=release.id,
                    product_id=entitlement.product_id,
                    plan_id=entitlement.plan_id,
                    granted_at=payment.paid_at,
                )
            )

        _audit(
            db,
            action="commerce.source_entitlement.grant",
            resource_type="source_delivery_entitlement",
            resource_id=entitlement.entitlement_reference,
            details={
                "customer_id": entitlement.customer_id,
                "order_reference": locked_order.order_reference,
                "purchase_reference": purchase.purchase_reference,
                "entitlement_reference": entitlement.entitlement_reference,
                "release_count": len(active_releases),
            },
        )
        granted.append(entitlement)

    db.flush()
    return granted


def list_customer_source_entitlements(
    db: Session, *, customer_id: int
) -> list[SourceDeliveryEntitlement]:
    return list(
        db.scalars(
            select(SourceDeliveryEntitlement)
            .join(
                CommercePurchase,
                and_(
                    CommercePurchase.id
                    == SourceDeliveryEntitlement.purchase_id,
                    CommercePurchase.customer_id
                    == SourceDeliveryEntitlement.customer_id,
                    CommercePurchase.order_id
                    == SourceDeliveryEntitlement.order_id,
                    CommercePurchase.product_id
                    == SourceDeliveryEntitlement.product_id,
                    CommercePurchase.plan_id
                    == SourceDeliveryEntitlement.plan_id,
                    CommercePurchase.offer_id
                    == SourceDeliveryEntitlement.offer_id,
                ),
            )
            .join(
                CommerceOrder,
                and_(
                    CommerceOrder.id == CommercePurchase.order_id,
                    CommerceOrder.customer_id == CommercePurchase.customer_id,
                ),
            )
            .join(
                CommerceOrderItem,
                and_(
                    CommerceOrderItem.id == CommercePurchase.order_item_id,
                    CommerceOrderItem.order_id == CommercePurchase.order_id,
                    CommerceOrderItem.product_id == CommercePurchase.product_id,
                    CommerceOrderItem.plan_id == CommercePurchase.plan_id,
                    CommerceOrderItem.offer_id == CommercePurchase.offer_id,
                ),
            )
            .where(
                SourceDeliveryEntitlement.customer_id == customer_id,
                CommercePurchase.customer_id == customer_id,
                CommercePurchase.status == CommercePurchaseStatus.PAID,
                CommerceOrder.status == CommerceOrderStatus.PAID,
                CommerceOrderItem.offer_type == ProductOfferType.SOURCE.value,
            )
            .order_by(SourceDeliveryEntitlement.id.desc())
        ).all()
    )


def get_customer_source_entitlement(
    db: Session, *, customer_id: int, entitlement_reference: str
) -> SourceDeliveryEntitlement | None:
    if not _PUBLIC_REFERENCE_RE.fullmatch(entitlement_reference or ""):
        return None
    chain = get_canonical_customer_entitlement_chain(
        db,
        customer_id=customer_id,
        entitlement_reference=entitlement_reference,
    )
    return chain[0] if chain is not None else None


def get_canonical_customer_entitlement_chain(
    db: Session,
    *,
    customer_id: int,
    entitlement_reference: str | None = None,
    entitlement_id: int | None = None,
) -> tuple[
    SourceDeliveryEntitlement,
    CommercePurchase,
    CommerceOrder,
    CommerceOrderItem,
] | None:
    """Resolve the complete owned commerce chain and fail closed on mismatch."""
    if entitlement_reference is not None and not _PUBLIC_REFERENCE_RE.fullmatch(
        entitlement_reference or ""
    ):
        return None
    if entitlement_reference is None and entitlement_id is None:
        return None

    statement = (
        select(
            SourceDeliveryEntitlement,
            CommercePurchase,
            CommerceOrder,
            CommerceOrderItem,
        )
        .join(
            CommercePurchase,
            and_(
                CommercePurchase.id == SourceDeliveryEntitlement.purchase_id,
                CommercePurchase.customer_id
                == SourceDeliveryEntitlement.customer_id,
                CommercePurchase.order_id == SourceDeliveryEntitlement.order_id,
                CommercePurchase.product_id
                == SourceDeliveryEntitlement.product_id,
                CommercePurchase.plan_id == SourceDeliveryEntitlement.plan_id,
                CommercePurchase.offer_id == SourceDeliveryEntitlement.offer_id,
            ),
        )
        .join(
            CommerceOrder,
            and_(
                CommerceOrder.id == CommercePurchase.order_id,
                CommerceOrder.customer_id == CommercePurchase.customer_id,
            ),
        )
        .join(
            CommerceOrderItem,
            and_(
                CommerceOrderItem.id == CommercePurchase.order_item_id,
                CommerceOrderItem.order_id == CommercePurchase.order_id,
                CommerceOrderItem.product_id == CommercePurchase.product_id,
                CommerceOrderItem.plan_id == CommercePurchase.plan_id,
                CommerceOrderItem.offer_id == CommercePurchase.offer_id,
            ),
        )
        .where(
            SourceDeliveryEntitlement.customer_id == customer_id,
            CommercePurchase.customer_id == customer_id,
            CommercePurchase.status == CommercePurchaseStatus.PAID,
            CommerceOrder.status == CommerceOrderStatus.PAID,
            CommerceOrderItem.offer_type == ProductOfferType.SOURCE.value,
        )
    )
    if entitlement_reference is not None:
        statement = statement.where(
            SourceDeliveryEntitlement.entitlement_reference
            == entitlement_reference
        )
    else:
        statement = statement.where(
            SourceDeliveryEntitlement.id == entitlement_id
        )

    row = db.execute(statement).one_or_none()
    if row is None:
        return None
    entitlement, purchase, order, item = row
    return entitlement, purchase, order, item


def list_available_entitlement_releases(
    db: Session, *, entitlement: SourceDeliveryEntitlement
) -> list[SourceArtifactRelease]:
    return list(
        db.scalars(
            select(SourceArtifactRelease)
            .join(
                SourceDeliveryEntitlementRelease,
                SourceDeliveryEntitlementRelease.release_id
                == SourceArtifactRelease.id,
            )
            .where(
                SourceDeliveryEntitlementRelease.entitlement_id == entitlement.id,
                SourceDeliveryEntitlementRelease.product_id
                == entitlement.product_id,
                SourceDeliveryEntitlementRelease.plan_id == entitlement.plan_id,
                SourceArtifactRelease.product_id == entitlement.product_id,
                SourceArtifactRelease.plan_id == entitlement.plan_id,
                SourceArtifactRelease.status == SourceArtifactReleaseStatus.ACTIVE,
            )
            .order_by(
                SourceArtifactRelease.released_at.desc(),
                SourceArtifactRelease.id.desc(),
            )
        ).all()
    )


def get_owned_active_release(
    db: Session,
    *,
    customer_id: int,
    entitlement_reference: str,
    release_reference: str,
) -> tuple[SourceDeliveryEntitlement, SourceArtifactRelease] | None:
    if not _PUBLIC_REFERENCE_RE.fullmatch(release_reference or ""):
        return None
    chain = get_canonical_customer_entitlement_chain(
        db,
        customer_id=customer_id,
        entitlement_reference=entitlement_reference,
    )
    if chain is None:
        return None
    entitlement, _, _, _ = chain
    if (
        entitlement.status is not SourceEntitlementStatus.ACTIVE
        or entitlement.entitlement_type is not SourceEntitlementType.SOURCE_CODE
    ):
        return None
    release = db.scalar(
        select(SourceArtifactRelease)
        .join(
            SourceDeliveryEntitlementRelease,
            SourceDeliveryEntitlementRelease.release_id
            == SourceArtifactRelease.id,
        )
        .where(
            SourceDeliveryEntitlementRelease.entitlement_id == entitlement.id,
            SourceDeliveryEntitlementRelease.product_id == entitlement.product_id,
            SourceDeliveryEntitlementRelease.plan_id == entitlement.plan_id,
            SourceArtifactRelease.release_reference == release_reference,
            SourceArtifactRelease.product_id == entitlement.product_id,
            SourceArtifactRelease.plan_id == entitlement.plan_id,
            SourceArtifactRelease.status == SourceArtifactReleaseStatus.ACTIVE,
        )
    )
    if release is None:
        return None
    return entitlement, release


def get_purchase(db: Session, purchase_id: int) -> CommercePurchase | None:
    return db.get(CommercePurchase, purchase_id)


def get_purchase_order_item(
    db: Session, purchase: CommercePurchase
) -> CommerceOrderItem | None:
    return db.get(CommerceOrderItem, purchase.order_item_id)


def get_purchase_order(
    db: Session, purchase: CommercePurchase
) -> CommerceOrder | None:
    return db.get(CommerceOrder, purchase.order_id)
