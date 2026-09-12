from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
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

    # B08A: group_id change safety
    if "group_id" in changes:
        new_group_id = changes["group_id"]
        old_group_id = package.group_id

        # Only check if group_id actually changes
        if old_group_id != new_group_id:
            # Validate new group_id if package requires Telegram membership delivery
            # Invalid group_id (null when membership delivery is expected) should be rejected
            # For now, we allow null as it may represent packages without group delivery

            # Check for active/non-expired entitlements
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
                # Reject unsafe group_id change
                # Canonical pattern: failure -> rollback, no rejected audit persistence
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Tidak dapat mengubah group_id: "
                        f"paket memiliki {active_count} member aktif. "
                        f"Perubahan group_id hanya diizinkan jika tidak ada "
                        f"entitlement aktif atau belum kedaluwarsa."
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