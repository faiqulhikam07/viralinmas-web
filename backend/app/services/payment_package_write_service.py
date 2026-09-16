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
    VipPackageDeleteRequest,
    VipPackageLifecycleUpdate,
    VipPackageUpdate,
)


NON_TERMINAL_TRANSACTION_STATUSES = ("pending", "processing")

NON_TERMINAL_ACTION_STATUSES = ("planned", "processing")

PACKAGE_DELETE_CONFIRMATION = "HAPUS"

PACKAGE_LIFECYCLE_CONFIRMATION = "RETIRE"

HARD_DELETE_DISABLED_MESSAGE = (
    "Hard delete dinonaktifkan. Gunakan retire/inactive."
)

PATCH_VISIBILITY_DISABLED_MESSAGE = (
    "Perubahan is_visible via PATCH dinonaktifkan. "
    "Gunakan endpoint lifecycle retire/reactivate."
)


class PackageLifecycleConflictError(Exception):
    def __init__(self, message: str, blockers: list[str] | None = None):
        super().__init__(message)
        self.blockers = blockers or [message]


class PackageNotFoundError(Exception):
    pass


class PackageHardDeleteDisabledError(PackageLifecycleConflictError):
    def __init__(self) -> None:
        super().__init__(HARD_DELETE_DISABLED_MESSAGE)


def package_is_retired(package: VipPackage) -> bool:
    return int(package.is_visible or 0) == 0


def package_usable_access_error(package: VipPackage) -> str | None:
    if not (package.nama or "").strip():
        return "Paket tidak memiliki nama yang valid."
    has_static_link = bool((package.link or "").strip())
    has_group_id = (
        package.group_id is not None and int(package.group_id) != 0
    )
    if not has_static_link and not has_group_id:
        return (
            "Paket tidak memiliki delivery configuration yang valid. "
            "Paket harus memiliki static link atau group_id."
        )
    return None


def count_non_terminal_transactions(
    db: Session,
    package_id: int,
) -> int:
    from app.models import PaymentTransaction, TransactionItem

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


def _assert_channel_binding_allowed(
    db: Session,
    *,
    group_id: int | None,
    link: str | None,
) -> None:
    from app.services.payment_channels_service import (
        find_matching_channel_for_update,
    )

    target_chat_id: int | None = None
    if group_id is not None:
        try:
            target_chat_id = int(group_id)
        except (TypeError, ValueError):
            target_chat_id = None
    if target_chat_id == 0:
        target_chat_id = None
    target_link = (link or "").strip() or None
    if target_chat_id is None and not target_link:
        return
    matched = find_matching_channel_for_update(
        db,
        target_chat_id=target_chat_id,
        target_link=target_link,
    )
    if matched is None:
        return
    from app.models import PaymentChannelStatus

    if matched.status == PaymentChannelStatus.INACTIVE:
        raise HTTPException(
            status_code=409,
            detail=(
                "Channel registry inactive, tidak dapat diikat ke paket baru. "
                "Reactivate/reverify via lifecycle terlebih dahulu."
            ),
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
        if int(package.is_visible or 0) == 1:
            usable_error = package_usable_access_error(package)
            if usable_error is not None:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Paket tidak dapat dibuat visible: "
                        + usable_error
                    ),
                )
        _assert_channel_binding_allowed(
            db,
            group_id=package.group_id,
            link=package.link,
        )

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

    if "is_visible" in changes:
        raise HTTPException(
            status_code=409,
            detail=PATCH_VISIBILITY_DISABLED_MESSAGE,
        )

    if "nama" in changes:
        value = changes["nama"]

        if value is not None:
            changes["nama"] = value.strip()

    if "group_id" in changes:
        new_group_id = changes["group_id"]
        old_group_id = package.group_id

        if old_group_id != new_group_id:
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

    new_group_id = changes.get("group_id", package.group_id)
    new_link = changes.get("link", package.link)
    new_nama = changes.get("nama", package.nama)
    old_group_id = package.group_id
    old_link = package.link
    binding_changed = (
        (old_group_id != new_group_id)
        or ((old_link or "").strip() != (new_link or "").strip())
    )
    if binding_changed:
        _assert_channel_binding_allowed(
            db,
            group_id=new_group_id,
            link=new_link,
        )

    if not package_is_retired(package):
        from types import SimpleNamespace

        usable_error = package_usable_access_error(
            SimpleNamespace(
                nama=new_nama,
                link=new_link,
                group_id=new_group_id,
            )
        )
        if usable_error is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Paket tidak dapat diperbarui: " + usable_error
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


def load_package_for_update(
    db: Session,
    package_id: int,
) -> VipPackage:
    package = db.scalar(
        select(VipPackage)
        .where(VipPackage.id == package_id)
        .with_for_update()
    )
    if package is None:
        raise PackageNotFoundError()
    return package


def set_package_retired(
    db: Session,
    owner: AdminUser,
    package: VipPackage,
    payload: VipPackageLifecycleUpdate,
) -> tuple[VipPackage, bool]:
    desired_retired = bool(payload.retired)
    currently_retired = package_is_retired(package)

    if desired_retired == currently_retired:
        return package, False

    if not desired_retired:
        usable_error = package_usable_access_error(package)
        if usable_error is not None:
            raise PackageLifecycleConflictError(
                "Paket tidak dapat diaktifkan kembali: " + usable_error,
                blockers=[usable_error],
            )

    package.is_visible = 0 if desired_retired else 1
    action = (
        "payment.package.retire"
        if desired_retired
        else "payment.package.reactivate"
    )

    try:
        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action=action,
                resource_type="vip_package",
                resource_id=str(package.id),
                description=(
                    f"Paket VIP {'di-retire' if desired_retired else 'diaktifkan kembali'}: "
                    f"{package.nama or package.id}"
                ),
                details={
                    "package_id": package.id,
                    "retired": desired_retired,
                    "is_visible": package.is_visible,
                    "reason": payload.reason.strip(),
                },
            )
        )

        db.commit()
        db.refresh(package)
        return package, True

    except Exception:
        db.rollback()
        raise


def delete_package(
    db: Session,
    owner: AdminUser,
    package: VipPackage,
    payload: VipPackageDeleteRequest,
) -> int:
    raise PackageHardDeleteDisabledError()
