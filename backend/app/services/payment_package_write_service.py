from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    VipPackage,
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