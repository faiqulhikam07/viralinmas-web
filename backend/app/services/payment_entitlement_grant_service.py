from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PaymentTransaction, TransactionItem, VipEntitlement, VipPackage


APPROVABLE_PACKAGE_TYPES = {"single", "take_several", "take_all"}


class PaymentEntitlementGrantError(Exception):
    pass


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def compute_extended_expiry(
    *,
    existing_expires_at: datetime | None,
    duration_days: int | None,
    reference_time: datetime | None = None,
) -> datetime | None:
    """Mirror payment-bot grant_entitlement expiry semantics.

    Lifetime package (duration_days is NULL) always becomes lifetime.
    Finite packages extend from a future expiry, otherwise from now.
    """
    if duration_days is None:
        return None
    if duration_days < 1:
        raise PaymentEntitlementGrantError("duration_days package tidak valid.")

    now = _as_utc(reference_time) or datetime.now(timezone.utc)
    existing = _as_utc(existing_expires_at)
    base = existing if existing is not None and existing > now else now
    return base + timedelta(days=int(duration_days))


def grant_transaction_entitlements(
    db: Session,
    *,
    transaction: PaymentTransaction,
    items: list[TransactionItem],
    packages: list[VipPackage],
    reference_time: datetime | None = None,
) -> list[VipEntitlement]:
    if transaction.status != "approved":
        return []

    package_type = (transaction.package_type or "").strip().lower()
    if package_type not in APPROVABLE_PACKAGE_TYPES:
        return []

    if transaction.user_id is None or int(transaction.user_id) <= 0:
        raise PaymentEntitlementGrantError("Telegram user_id transaksi tidak valid.")

    code = (transaction.transaction_code or "").strip()
    if not code:
        raise PaymentEntitlementGrantError("Transaction code tidak tersedia.")

    package_map = {int(package.id): package for package in packages}
    seen: set[int] = set()
    granted: list[VipEntitlement] = []
    now = _as_utc(reference_time) or datetime.now(timezone.utc)

    source = (
        "manual_owner"
        if (transaction.source or "").strip() == "manual_owner"
        else "transaction"
    )

    for item in items:
        package_id = int(item.package_id)
        if package_id in seen:
            continue
        seen.add(package_id)

        package = package_map.get(package_id)
        if package is None:
            raise PaymentEntitlementGrantError(
                f"Package ID {package_id} tidak ditemukan saat grant entitlement."
            )

        entitlement = db.scalar(
            select(VipEntitlement)
            .where(
                VipEntitlement.user_id == int(transaction.user_id),
                VipEntitlement.package_id == package_id,
            )
            .with_for_update()
        )

        expires_at = compute_extended_expiry(
            existing_expires_at=(entitlement.expires_at if entitlement else None),
            duration_days=package.duration_days,
            reference_time=now,
        )

        if entitlement is None:
            entitlement = VipEntitlement(
                user_id=int(transaction.user_id),
                package_id=package_id,
                source=source,
                source_ref=code,
                status="active",
                approved_by=transaction.created_by,
                note="Entitlement dari transaksi approved",
                expires_at=expires_at,
                created_at=now,
                updated_at=now,
            )
            db.add(entitlement)
        else:
            entitlement.source = source
            entitlement.source_ref = code or entitlement.source_ref
            entitlement.status = "active"
            if transaction.created_by is not None:
                entitlement.approved_by = transaction.created_by
            entitlement.note = "Entitlement dari transaksi approved"
            entitlement.expires_at = expires_at
            entitlement.updated_at = now

        granted.append(entitlement)

    db.flush()
    return granted
