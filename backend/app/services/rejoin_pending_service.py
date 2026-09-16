from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    AdminUser,
    AuditLog,
    BotBlocklist,
    PersonalInviteLink,
    RejoinPending,
    VipEntitlement,
    VipPackage,
)
from app.models.vip_entitlement import (
    entitlement_is_active,
    entitlement_is_expired,
)
from app.services.payment_personal_invite_service import (
    validate_existing_personal_invite,
)
from app.services.telegram_action_service import (
    enqueue_telegram_action,
)


PAYMENT_BOT_KEY = "payment"


class RejoinPendingNotFoundError(Exception):
    pass


class RejoinPendingConflictError(Exception):
    def __init__(self, message: str, blockers: list[str] | None = None):
        super().__init__(message)
        self.blockers = blockers or []


def _parse_data(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "package_id": data.get("package_id"),
        "status": data.get("status", "pending"),
        "reason": data.get("reason"),
        "requested_at": data.get("requested_at"),
    }


def _validate_personal_invite_shape(
    record: PersonalInviteLink,
) -> bool:
    link = (record.invite_link or "").strip()
    if not link:
        return False
    if not link.startswith("https://t.me/"):
        return False
    return True


def load_rejoin_request(
    db: Session,
    user_id: int,
    *,
    for_update: bool = False,
) -> RejoinPending:
    query = (
        select(RejoinPending)
        .where(RejoinPending.user_id == user_id)
    )
    if for_update:
        query = query.with_for_update()
    record = db.scalar(query)
    if record is None:
        raise RejoinPendingNotFoundError(
            f"RejoinPending untuk user {user_id} tidak ditemukan."
        )
    return record


def build_detail_context(
    db: Session,
    record: RejoinPending,
) -> dict[str, Any]:
    data = _parse_data(record.data)
    package_id = data.get("package_id")

    package = None
    package_exists = False
    package_name = None
    package_group_id = None
    if package_id is not None:
        package = db.get(VipPackage, int(package_id))
        package_exists = package is not None
        if package is not None:
            package_name = package.nama
            package_group_id = (
                int(package.group_id)
                if package.group_id
                else None
            )

    blocked = db.scalar(
        select(BotBlocklist).where(
            BotBlocklist.user_id == record.user_id,
            BotBlocklist.is_blocked.is_(True),
        )
    )
    user_blocked = blocked is not None

    entitlement = db.scalar(
        select(VipEntitlement).where(
            VipEntitlement.user_id == record.user_id,
            VipEntitlement.package_id == int(package_id)
            if package_id
            else False,
        )
    )
    current_entitlement_status = (
        entitlement.status if entitlement else None
    )
    current_entitlement_active = (
        entitlement_is_active(entitlement)
        if entitlement
        else False
    )

    has_existing_personal_invite = False
    existing_invite_valid = False
    if package_id is not None:
        existing_invite = db.scalar(
            select(PersonalInviteLink).where(
                PersonalInviteLink.user_id == record.user_id,
                PersonalInviteLink.package_id == int(package_id),
            ).limit(1)
        )
        if existing_invite is not None and not existing_invite.is_retired:
            has_existing_personal_invite = True
            try:
                validate_existing_personal_invite(
                    existing_invite,
                    chat_id=int(package.group_id) if package else 0,
                )
                if _validate_personal_invite_shape(existing_invite):
                    existing_invite_valid = True
            except Exception:
                pass

    status = data.get("status", "pending")
    is_actionable = status == "pending"

    blockers: list[str] = []
    if not is_actionable:
        blockers.append(
            f"Request status '{status}' bukan 'pending'."
        )
    if not package_exists:
        blockers.append("Package tidak ditemukan.")
    if package is not None and int(package.is_visible or 0) == 0:
        blockers.append(
            "Package retired/tidak tersedia untuk rejoin baru."
        )
    if package and (
        package.group_id is None
        or int(package.group_id) == 0
    ):
        blockers.append("Package tidak memiliki group_id valid.")
    if user_blocked:
        blockers.append("User diblokir di BotBlocklist.")
    if not current_entitlement_active:
        blockers.append(
            "User tidak memiliki entitlement aktif untuk package ini."
        )
    if (
        entitlement is not None
        and current_entitlement_active
        and entitlement_is_expired(entitlement)
    ):
        blockers.append(
            "Entitlement aktif tetapi sudah kedaluwarsa."
        )

    can_approve = is_actionable and len(blockers) == 0
    can_reject = is_actionable

    return {
        "user_id": record.user_id,
        "data": data,
        "package_exists": package_exists,
        "package_name": package_name,
        "package_group_id": package_group_id,
        "user_blocked": user_blocked,
        "current_entitlement_status": current_entitlement_status,
        "current_entitlement_active": current_entitlement_active,
        "has_existing_personal_invite": has_existing_personal_invite,
        "existing_invite_valid": existing_invite_valid,
        "can_approve": can_approve,
        "can_reject": can_reject,
        "blockers": blockers,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
    }


def get_rejoin_outbox_policy() -> dict[str, Any]:
    environment = settings.app_env
    execution_enabled = (
        environment == "production"
        and settings.telegram_live_execution is True
        and settings.telegram_membership_execution_enabled is True
    )
    return {
        "environment": environment,
        "execution_enabled": execution_enabled,
    }


def approve_rejoin(
    db: Session,
    *,
    owner: AdminUser,
    user_id: int,
) -> dict[str, Any]:
    record = load_rejoin_request(db, user_id, for_update=True)
    detail = build_detail_context(db, record)

    if not detail["can_approve"]:
        raise RejoinPendingConflictError(
            "Rejoin request tidak dapat di-approve.",
            blockers=detail["blockers"],
        )

    data = detail["data"]
    package_id = int(data["package_id"])
    package = db.get(VipPackage, package_id)
    now = datetime.now(timezone.utc)

    existing_invite = db.scalar(
        select(PersonalInviteLink).where(
            PersonalInviteLink.user_id == user_id,
            PersonalInviteLink.package_id == package_id,
            PersonalInviteLink.is_retired.is_(False),
        ).limit(1)
    )

    link_reused = False
    personal_invite_link_id = None
    if existing_invite is not None:
        try:
            validate_existing_personal_invite(
                existing_invite,
                chat_id=int(package.group_id),
            )
            if _validate_personal_invite_shape(existing_invite):
                link_reused = True
                personal_invite_link_id = int(existing_invite.id)
        except Exception:
            pass

    record.data = {
        **record.data,
        "status": "approved",
        "approved_at": now.isoformat(),
        "approved_by": owner.id,
    }
    record.updated_at = now

    request_ts = (
        record.created_at.isoformat()
        if record.created_at
        else now.isoformat()
    )
    operation_id = f"rejoin-approve-{user_id}-{package_id}-{request_ts}"
    idempotency_key = (
        f"payment:rejoin:{user_id}:approve:{operation_id}"
    )

    telegram_action = enqueue_telegram_action(
        db=db,
        action_type="membership_restore",
        bot_key=PAYMENT_BOT_KEY,
        user_id=user_id,
        chat_id=int(package.group_id),
        package_id=package_id,
        membership_action="restore",
        idempotency_key=idempotency_key,
        created_by=owner.id,
        payload={
            **get_rejoin_outbox_policy(),
            "source": "rejoin_approve",
            "operation_id": operation_id,
            "membership_action": "restore",
            "package_name": package.nama,
            "group_id": int(package.group_id),
            "personal_invite_link_id": personal_invite_link_id,
            "link_reused": link_reused,
            "reason": data.get("reason"),
        },
    )

    db.add(
        AuditLog(
            admin_user_id=owner.id,
            action="payment.rejoin.approve",
            resource_type="rejoin_pending",
            resource_id=str(user_id),
            description=(
                f"Rejoin request untuk user {user_id} "
                f"di-approve oleh owner."
            ),
            details={
                "user_id": user_id,
                "package_id": package_id,
                "package_name": package.nama,
                "personal_invite_link_id": personal_invite_link_id,
                "link_reused": link_reused,
                "telegram_action_id": telegram_action.id,
                "telegram_action_status": telegram_action.status,
            },
        )
    )

    db.commit()
    db.refresh(record)

    return {
        "user_id": user_id,
        "decision": "approve",
        "status": "approved",
        "message": (
            f"Rejoin request user {user_id} di-approve. "
            f"{'Link existing valid digunakan' if link_reused else 'Link akan diproses oleh worker'} "
            f"(ID {personal_invite_link_id}). "
            f"Telegram action planned (ID {telegram_action.id})."
        ),
        "personal_invite_link_id": personal_invite_link_id,
        "telegram_action_id": telegram_action.id,
        "link_reused": link_reused,
    }


def reject_rejoin(
    db: Session,
    *,
    owner: AdminUser,
    user_id: int,
    reason: str,
) -> dict[str, Any]:
    record = load_rejoin_request(db, user_id, for_update=True)
    detail = build_detail_context(db, record)

    if not detail["can_reject"]:
        raise RejoinPendingConflictError(
            "Rejoin request tidak dapat di-reject.",
            blockers=detail["blockers"],
        )

    data = detail["data"]
    package_id = data.get("package_id")
    now = datetime.now(timezone.utc)

    record.data = {
        **record.data,
        "status": "rejected",
        "rejected_at": now.isoformat(),
        "rejected_by": owner.id,
        "reject_reason": reason,
    }
    record.updated_at = now

    db.add(
        AuditLog(
            admin_user_id=owner.id,
            action="payment.rejoin.reject",
            resource_type="rejoin_pending",
            resource_id=str(user_id),
            description=(
                f"Rejoin request untuk user {user_id} "
                f"di-reject oleh owner."
            ),
            details={
                "user_id": user_id,
                "package_id": package_id,
                "reason": reason,
            },
        )
    )

    db.commit()
    db.refresh(record)

    return {
        "user_id": user_id,
        "decision": "reject",
        "status": "rejected",
        "message": (
            f"Rejoin request user {user_id} di-reject."
        ),
        "personal_invite_link_id": None,
        "telegram_action_id": None,
        "link_reused": False,
    }
