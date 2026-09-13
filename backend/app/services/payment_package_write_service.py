from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    PaymentTransaction,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)
from app.models.vip_entitlement import (
    active_entitlement_predicate,
)
from app.schemas.payment_package_write import (
    VipPackageCreate,
    VipPackageUpdate,
)


NON_TERMINAL_TRANSACTION_STATUSES = ("pending", "processing")


def count_non_terminal_transactions(
    db: Session,
    package_id: int,
) -> int:
    """Count in-flight transactions that reference the package.

    TransactionItem.package_id is the live package reference for a
    transaction; it is linked to its PaymentTransaction via
    transaction_code (same join used by load_context and
    load_transaction_bundle).
    """
    return int(
        db.scalar(
            select(func.count())
            .select_from(TransactionItem)
            .join(
                PaymentTransaction,
                PaymentTransaction.transaction_code
                == TransactionItem.transaction_code,
            )
            .where(
                TransactionItem.package_id == package_id,
                PaymentTransaction.status.in_(
                    NON_TERMINAL_TRANSACTION_STATUSES
                ),
            )
        )
        or 0
    )


def create_package(
    db: Session,
    owner: AdminUser,
    payload: VipPackageCreate,
) -> VipPackage:
    package = VipPackage(
        nama=payload.nama.strip(),
        harga=payload.harga,
        duration_days=payload.duration_days,
        group_id=payload.group_id,
        link=payload.link,
        banner_file_id=payload.banner_file_id,
        caption=payload.caption,
        is_visible=payload.is_visible,
    )

    try:
        db.add(package)
        db.flush()

        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action="payment.package.create",
                resource_type="vip_package",
                resource_id=str(package.id),
                description=(
                    f"Paket VIP dibuat: "
                    f"{package.nama or package.id}"
                ),
                details={
                    "package_id": package.id,
                    "fields": [
                        "nama",
                        "harga",
                        "duration_days",
                        "group_id",
                        "link",
                        "banner_file_id",
                        "caption",
                        "is_visible",
                    ],
                },
            )
        )

        db.commit()
        db.refresh(package)

        return package

    except Exception:
        db.rollback()
        raise


def update_package(
    db: Session,
    owner: AdminUser,
    package: VipPackage,
    payload: VipPackageUpdate,
) -> VipPackage:
    changes = payload.model_dump(
        exclude_unset=True
    )

    if "nama" in changes:
        value = changes["nama"]

        if value is not None:
            changes["nama"] = value.strip()

    # B08A/B08C: fulfillment-critical field mutation safety
    # group_id, link, and duration_days are read LIVE at transaction
    # finalization. While a non-terminal transaction references this
    # package, mutating them would silently drift the delivery target
    # or entitlement duration of that transaction.
    if "group_id" in changes:
        new_group_id = changes["group_id"]
        old_group_id = package.group_id

        # Only check if group_id actually changes
        if old_group_id != new_group_id:
            # B08A: active-entitlement guard (preserved verbatim)
            active_count = int(
                db.scalar(
                    select(func.count())
                    .select_from(VipEntitlement)
                    .where(
                        VipEntitlement.package_id == package.id,
                        active_entitlement_predicate(),
                    )
                )
                or 0
            )

            if active_count > 0:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Tidak dapat mengubah group_id: "
                        f"paket memiliki {active_count} member aktif. "
                        f"Perubahan group_id hanya diizinkan jika tidak ada "
                        f"entitlement aktif atau belum kedaluwarsa."
                    ),
                )

            # B08C: in-flight transaction guard
            in_flight_count = count_non_terminal_transactions(
                db, int(package.id)
            )
            if in_flight_count > 0:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Tidak dapat mengubah group_id: "
                        f"paket memiliki {in_flight_count} transaksi "
                        f"sedang berlangsung (pending/processing). "
                        f"Perubahan group_id hanya diizinkan setelah "
                        f"semua transaksi finished."
                    ),
                )

    if "link" in changes:
        new_link = changes["link"]
        old_link = package.link

        # Normalize on strip: blank variants are functionally identical
        if (old_link or "").strip() != (new_link or "").strip():
            in_flight_count = count_non_terminal_transactions(
                db, int(package.id)
            )
            if in_flight_count > 0:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Tidak dapat mengubah link: "
                        f"paket memiliki {in_flight_count} transaksi "
                        f"sedang berlangsung (pending/processing). "
                        f"Perubahan link hanya diizinkan setelah "
                        f"semua transaksi finished."
                    ),
                )

    if "duration_days" in changes:
        new_duration_days = changes["duration_days"]
        old_duration_days = package.duration_days

        if old_duration_days != new_duration_days:
            in_flight_count = count_non_terminal_transactions(
                db, int(package.id)
            )
            if in_flight_count > 0:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Tidak dapat mengubah duration_days: "
                        f"paket memiliki {in_flight_count} transaksi "
                        f"sedang berlangsung (pending/processing). "
                        f"Perubahan duration_days hanya diizinkan setelah "
                        f"semua transaksi finished."
                    ),
                )

    changed_fields = []

    for field, value in changes.items():
        old_value = getattr(
            package,
            field,
        )

        if old_value != value:
            setattr(
                package,
                field,
                value,
            )

            changed_fields.append(field)

    if not changed_fields:
        return package

    try:
        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action="payment.package.update",
                resource_type="vip_package",
                resource_id=str(package.id),
                description=(
                    f"Paket VIP diperbarui: "
                    f"{package.nama or package.id}"
                ),
                details={
                    "package_id": package.id,
                    "changed_fields": changed_fields,
                },
            )
        )

        db.commit()
        db.refresh(package)

        return package

    except Exception:
        db.rollback()
        raise