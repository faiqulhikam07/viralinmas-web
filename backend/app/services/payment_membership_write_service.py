from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    AdminUser,
    AuditLog,
    BotBlocklist,
    MemberLink,
    VipEntitlement,
    VipPackage,
)
from app.models.vip_entitlement import (
    active_entitlement_predicate,
    entitlement_is_active,
    entitlement_is_expired,
)
from app.schemas.payment_membership_write import (
    MembershipRestoreRequest,
    MembershipRevokeRequest,
)
from app.services.telegram_action_service import (
    enqueue_membership_action,
)


PAYMENT_BOT_KEY = "payment"


def get_membership_outbox_policy():
    environment = settings.app_env

    execution_enabled = (
        environment == "production"
        and settings.telegram_live_execution
        is True
        and (
            settings
            .telegram_membership_execution_enabled
            is True
        )
    )

    return {
        "environment": environment,
        "execution_enabled": execution_enabled,
    }



class NothingToRevokeError(Exception):
    pass


class NothingToRestoreError(Exception):
    pass


class RestoreBlockedError(Exception):
    pass


class PackageNotFoundError(Exception):
    pass


class UserBlockedError(Exception):
    pass


class GroupIdMissingError(Exception):
    pass


def revoke_membership(
    db: Session,
    owner: AdminUser,
    user_id: int,
    package_id: int,
    payload: MembershipRevokeRequest,
):
    package = db.get(
        VipPackage,
        package_id,
    )

    if package is None:
        raise PackageNotFoundError()

    if (
        package.group_id is None
        or package.group_id == 0
    ):
        raise GroupIdMissingError(
            "Paket tidak memiliki group_id. Revoke ditolak."
        )

    try:
        entitlements = list(
            db.scalars(
                select(VipEntitlement)
                .where(
                    VipEntitlement.user_id
                    == user_id,
                    VipEntitlement.package_id
                    == package_id,
                    active_entitlement_predicate(),
                )
                .with_for_update()
            ).all()
        )

        member_links = list(
            db.scalars(
                select(MemberLink)
                .where(
                    MemberLink.user_id
                    == user_id,
                    MemberLink.package_id
                    == package_id,
                    MemberLink.status
                    == "Aktif",
                )
                .with_for_update()
            ).all()
        )

        if (
            not entitlements
            and not member_links
        ):
            raise NothingToRevokeError()

        now = datetime.now(
            timezone.utc
        )

        entitlement_ids: list[int] = []

        for entitlement in entitlements:
            entitlement.status = "revoked"
            entitlement.updated_at = now

            entitlement_ids.append(
                entitlement.id
            )

        member_link_ids: list[int] = []

        for member_link in member_links:
            member_link.status = "Dihapus"

            member_link_ids.append(
                member_link.id
            )

        operation_id = str(
            uuid4()
        )

        telegram_action = (
            enqueue_membership_action(
                db=db,
                membership_action="revoke",
                bot_key=PAYMENT_BOT_KEY,
                user_id=user_id,
                package_id=package_id,
                chat_id=package.group_id,
                idempotency_key=(
                    "membership-revoke:"
                    f"{user_id}:"
                    f"{package_id}:"
                    f"{operation_id}"
                ),
                created_by=owner.id,
                payload={
                    **get_membership_outbox_policy(),
                    "source": (
                        "membership_management"
                    ),
                    "operation_id": (
                        operation_id
                    ),
                    "membership_action": (
                        "revoke"
                    ),
                    "package_name": (
                        package.nama
                    ),
                    "group_id": (
                        package.group_id
                    ),
                    "reason": (
                        payload.reason.strip()
                    ),
                    "entitlement_ids": (
                        entitlement_ids
                    ),
                    "member_link_ids": (
                        member_link_ids
                    ),
                },
            )
        )

        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action=(
                    "payment.membership.revoke"
                ),
                resource_type="membership",
                resource_id=(
                    f"{user_id}:{package_id}"
                ),
                description=(
                    "Membership VIP direvoke "
                    f"untuk user {user_id}, "
                    f"package {package_id}"
                ),
                details={
                    "user_id": user_id,
                    "package_id": package_id,
                    "package_name": (
                        package.nama
                    ),
                    "reason": (
                        payload.reason.strip()
                    ),
                    "operation_id": (
                        operation_id
                    ),
                    "entitlement_ids": (
                        entitlement_ids
                    ),
                    "member_link_ids": (
                        member_link_ids
                    ),
                    "telegram_action_id": (
                        telegram_action.id
                    ),
                    "telegram_action_status": (
                        telegram_action.status
                    ),
                    "telegram_action_performed": (
                        False
                    ),
                },
            )
        )

        db.commit()

        return {
            "user_id": user_id,
            "package_id": package_id,
            "package_name": package.nama,
            "entitlement_ids": (
                entitlement_ids
            ),
            "entitlements_revoked": len(
                entitlement_ids
            ),
            "member_link_ids": (
                member_link_ids
            ),
            "member_links_deactivated": len(
                member_link_ids
            ),
            "telegram_action_performed": (
                False
            ),
            "message": (
                "Membership berhasil direvoke "
                f"di database Web {settings.app_env}. "
                "Telegram action sudah dibuat "
                f"sebagai outbox planned "
                f"(Action ID {telegram_action.id}). "
                "Telegram API belum dijalankan."
            ),
        }

    except NothingToRevokeError:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


def restore_membership(
    db: Session,
    owner: AdminUser,
    user_id: int,
    package_id: int,
    payload: MembershipRestoreRequest,
):
    package = db.get(
        VipPackage,
        package_id,
    )

    if package is None:
        raise PackageNotFoundError()

    blocked = db.scalar(
        select(BotBlocklist).where(
            BotBlocklist.user_id == user_id,
            BotBlocklist.is_blocked.is_(True),
        )
    )
    if blocked is not None:
        raise UserBlockedError(
            "User terdaftar di blocklist. Restore ditolak."
        )

    if (
        package.group_id is None
        or package.group_id == 0
    ):
        raise GroupIdMissingError(
            "Paket tidak memiliki group_id. Restore ditolak."
        )

    try:
        all_entitlements = list(
            db.scalars(
                select(VipEntitlement)
                .where(
                    VipEntitlement.user_id
                    == user_id,
                    VipEntitlement.package_id
                    == package_id,
                )
                .with_for_update()
            ).all()
        )

        all_member_links = list(
            db.scalars(
                select(MemberLink)
                .where(
                    MemberLink.user_id
                    == user_id,
                    MemberLink.package_id
                    == package_id,
                )
                .with_for_update()
            ).all()
        )

        now = datetime.now(
            timezone.utc
        )

        expired_entitlements = [
            item
            for item in all_entitlements
            if entitlement_is_expired(
                item,
                reference_time=now,
            )
        ]

        revoked_entitlements = [
            item
            for item in all_entitlements
            if (
                item.status == "revoked"
                and not entitlement_is_expired(
                    item,
                    reference_time=now,
                )
            )
        ]

        inactive_member_links = [
            item
            for item in all_member_links
            if item.status == "Dihapus"
        ]

        active_entitlements = [
            item
            for item in all_entitlements
            if entitlement_is_active(
                item,
                reference_time=now,
            )
        ]

        active_member_links = [
            item
            for item in all_member_links
            if item.status == "Aktif"
        ]

        if expired_entitlements:
            raise RestoreBlockedError(
                "Restore diblokir karena "
                "entitlement sudah kedaluwarsa. "
                "Lakukan perpanjangan dengan "
                "masa berlaku baru."
            )

        if (
            not revoked_entitlements
            and not inactive_member_links
        ):
            raise NothingToRestoreError()

        if (
            active_entitlements
            or active_member_links
        ):
            raise RestoreBlockedError(
                "Restore diblokir karena user "
                "sudah mempunyai akses aktif "
                "untuk package tersebut."
            )

        for candidate in inactive_member_links:
            transaction_code = (
                candidate.transaction_code
                or ""
            ).strip()

            if not transaction_code:
                continue

            conflict_id = db.scalar(
                select(MemberLink.id)
                .where(
                    MemberLink.id
                    != candidate.id,
                    MemberLink.package_id
                    == package_id,
                    MemberLink.transaction_code
                    == transaction_code,
                    MemberLink.status
                    == "Aktif",
                )
                .limit(1)
            )

            if conflict_id is not None:
                raise RestoreBlockedError(
                    "Restore diblokir karena "
                    "terdapat provisioning aktif "
                    "lain dengan transaction_code "
                    "dan package yang sama."
                )

        entitlement_ids: list[int] = []

        for entitlement in revoked_entitlements:
            entitlement.status = "active"
            entitlement.updated_at = now

            entitlement_ids.append(
                entitlement.id
            )

        member_link_ids: list[int] = []

        for member_link in inactive_member_links:
            member_link.status = "Aktif"

            member_link_ids.append(
                member_link.id
            )

        operation_id = str(
            uuid4()
        )

        telegram_action = (
            enqueue_membership_action(
                db=db,
                membership_action="restore",
                bot_key=PAYMENT_BOT_KEY,
                user_id=user_id,
                package_id=package_id,
                chat_id=package.group_id,
                idempotency_key=(
                    "membership-restore:"
                    f"{user_id}:"
                    f"{package_id}:"
                    f"{operation_id}"
                ),
                created_by=owner.id,
                payload={
                    **get_membership_outbox_policy(),
                    "source": (
                        "membership_management"
                    ),
                    "operation_id": (
                        operation_id
                    ),
                    "membership_action": (
                        "restore"
                    ),
                    "package_name": (
                        package.nama
                    ),
                    "group_id": (
                        package.group_id
                    ),
                    "reason": (
                        payload.reason.strip()
                    ),
                    "entitlement_ids": (
                        entitlement_ids
                    ),
                    "member_link_ids": (
                        member_link_ids
                    ),
                },
            )
        )

        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action=(
                    "payment.membership.restore"
                ),
                resource_type="membership",
                resource_id=(
                    f"{user_id}:{package_id}"
                ),
                description=(
                    "Membership VIP direstore "
                    f"untuk user {user_id}, "
                    f"package {package_id}"
                ),
                details={
                    "user_id": user_id,
                    "package_id": package_id,
                    "package_name": (
                        package.nama
                    ),
                    "reason": (
                        payload.reason.strip()
                    ),
                    "operation_id": (
                        operation_id
                    ),
                    "entitlement_ids": (
                        entitlement_ids
                    ),
                    "member_link_ids": (
                        member_link_ids
                    ),
                    "telegram_action_id": (
                        telegram_action.id
                    ),
                    "telegram_action_status": (
                        telegram_action.status
                    ),
                    "telegram_action_performed": (
                        False
                    ),
                },
            )
        )

        db.commit()

        return {
            "user_id": user_id,
            "package_id": package_id,
            "package_name": package.nama,
            "entitlement_ids": (
                entitlement_ids
            ),
            "entitlements_restored": len(
                entitlement_ids
            ),
            "member_link_ids": (
                member_link_ids
            ),
            "member_links_restored": len(
                member_link_ids
            ),
            "telegram_action_performed": (
                False
            ),
            "message": (
                "Membership berhasil direstore "
                f"di database Web {settings.app_env}. "
                "Telegram action sudah dibuat "
                f"sebagai outbox planned "
                f"(Action ID {telegram_action.id}). "
                "Telegram API belum dijalankan."
            ),
        }

    except (
        NothingToRestoreError,
        RestoreBlockedError,
        UserBlockedError,
        GroupIdMissingError,
    ):
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise
