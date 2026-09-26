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


def _normalize_package_ids(raw_ids: list[Any] | None) -> list[int]:
    """Normalize and deduplicate package IDs from various input formats."""
    if not raw_ids:
        return []
    normalized = []
    for raw_id in raw_ids:
        try:
            pkg_id = int(raw_id)
        except (TypeError, ValueError):
            continue
        if pkg_id not in normalized:
            normalized.append(pkg_id)
    return normalized


def _is_legacy_format(data: dict[str, Any]) -> bool:
    """Check if data uses legacy Web format (single package_id, no multi-package fields)."""
    has_multi_pkg = bool(data.get("selected_pkgs") or data.get("owner_selected_pkgs"))
    has_legacy_pkg = data.get("package_id") is not None
    return has_legacy_pkg and not has_multi_pkg


def _parse_data(data: dict[str, Any]) -> dict[str, Any]:
    """Parse and normalize rejoin data from Bot or Web format.

    Bot format (authoritative):
    - selected_pkgs: list[int] - user's initial package selection
    - owner_selected_pkgs: list[int] - owner's verified selection (authoritative after owner action)
    - eligible_package_ids: list[int] - for profile_entitlement source
    - request_source: "proof" | "profile_entitlement"
    - request_code: str
    - photo_id: str
    - messages: list[dict]

    Web legacy format:
    - package_id: int (single)
    - status: str
    - reason: str
    - requested_at: str

    Returns normalized dict with all fields.
    """
    selected_pkgs = _normalize_package_ids(data.get("selected_pkgs"))
    owner_selected_pkgs = _normalize_package_ids(data.get("owner_selected_pkgs"))
    eligible_package_ids = _normalize_package_ids(data.get("eligible_package_ids"))

    status = data.get("status")
    if status is None:
        status = "pending"

    return {
        "package_id": data.get("package_id"),
        "status": status,
        "reason": data.get("reason"),
        "requested_at": data.get("requested_at"),
        "selected_pkgs": selected_pkgs,
        "owner_selected_pkgs": owner_selected_pkgs,
        "eligible_package_ids": eligible_package_ids,
        "request_source": data.get("request_source"),
        "request_code": data.get("request_code"),
        "photo_id": data.get("photo_id"),
    }


def _get_authoritative_packages(data: dict[str, Any]) -> list[int]:
    """Get the authoritative package list for this rejoin request.

    Priority:
    1. owner_selected_pkgs (if owner has made selections)
    2. selected_pkgs (user's initial selection)
    3. Fallback to legacy package_id
    """
    owner_selected = data.get("owner_selected_pkgs", [])
    if owner_selected:
        return owner_selected

    selected = data.get("selected_pkgs", [])
    if selected:
        return selected

    legacy_id = data.get("package_id")
    if legacy_id is not None:
        return [int(legacy_id)]

    return []


def _filter_eligible_packages(
    package_ids: list[int],
    data: dict[str, Any],
) -> list[int]:
    """Filter packages by eligible_package_ids if request_source is profile_entitlement."""
    request_source = data.get("request_source")
    if request_source != "profile_entitlement":
        return package_ids

    eligible = set(data.get("eligible_package_ids", []))
    if not eligible:
        return []

    return [pid for pid in package_ids if pid in eligible]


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
    is_legacy = _is_legacy_format(record.data)
    package_ids = _get_authoritative_packages(data)
    package_ids = _filter_eligible_packages(package_ids, data)

    packages = []
    package_names = []
    package_group_ids = []
    package_exists_map = {}
    current_entitlement_statuses = {}
    current_entitlement_active_map = {}
    has_existing_personal_invites = {}
    existing_invite_valid_map = {}
    entitlement_map = {}

    for pkg_id in package_ids:
        package = db.get(VipPackage, pkg_id)
        package_exists = package is not None
        package_exists_map[pkg_id] = package_exists

        if package is not None:
            packages.append(package)
            package_names.append(package.nama)
            package_group_ids.append(
                int(package.group_id) if package.group_id else 0
            )
        else:
            package_names.append(f"Package #{pkg_id} (deleted)")
            package_group_ids.append(0)

        entitlement = db.scalar(
            select(VipEntitlement).where(
                VipEntitlement.user_id == record.user_id,
                VipEntitlement.package_id == pkg_id,
            )
        )
        # Use getattr for compatibility with mock objects in tests
        entitlement_status = getattr(entitlement, "status", None) if entitlement else None
        current_entitlement_statuses[pkg_id] = entitlement_status
        # Check if entitlement has required attributes before calling entitlement_is_active
        if entitlement and hasattr(entitlement, "status") and hasattr(entitlement, "expires_at"):
            current_entitlement_active_map[pkg_id] = entitlement_is_active(entitlement)
        else:
            current_entitlement_active_map[pkg_id] = False
        # Store entitlement for expired check to avoid extra scalar call
        entitlement_map[pkg_id] = entitlement

        existing_invite = db.scalar(
            select(PersonalInviteLink).where(
                PersonalInviteLink.user_id == record.user_id,
                PersonalInviteLink.package_id == pkg_id,
                PersonalInviteLink.is_retired.is_(False),
            ).limit(1)
        )
        has_invite = existing_invite is not None
        has_existing_personal_invites[pkg_id] = has_invite

        invite_valid = False
        if has_invite:
            try:
                validate_existing_personal_invite(
                    existing_invite,
                    chat_id=int(package.group_id) if package else 0,
                )
                if _validate_personal_invite_shape(existing_invite):
                    invite_valid = True
            except Exception:
                pass
        existing_invite_valid_map[pkg_id] = invite_valid

    status = data.get("status", "pending")
    is_actionable = status == "pending"

    blocked = db.scalar(
        select(BotBlocklist).where(
            BotBlocklist.user_id == record.user_id,
            BotBlocklist.is_blocked.is_(True),
        )
    )
    user_blocked = blocked is not None

    blockers: list[str] = []
    if not is_actionable:
        blockers.append(f"Request status '{status}' bukan 'pending'.")
    if not package_ids:
        if is_legacy:
            blockers.append("Package tidak ditemukan.")
        else:
            blockers.append("Tidak ada paket yang valid untuk request ini.")
    for pkg_id in package_ids:
        if not package_exists_map.get(pkg_id, False):
            blockers.append("Package tidak ditemukan.")
        pkg = db.get(VipPackage, pkg_id)
        if pkg is not None and int(pkg.is_visible or 0) == 0:
            blockers.append("Package retired/tidak tersedia untuk rejoin baru.")
        if pkg is not None and (
            pkg.group_id is None or int(pkg.group_id) == 0
        ):
            blockers.append("Package tidak memiliki group_id valid.")
        if not current_entitlement_active_map.get(pkg_id, False):
            blockers.append(
                "User tidak memiliki entitlement aktif untuk package ini."
            )
        if (
            current_entitlement_active_map.get(pkg_id, False)
            and entitlement_is_expired(entitlement_map.get(pkg_id))
        ):
            blockers.append(
                "Entitlement aktif tetapi sudah kedaluwarsa."
            )
    if user_blocked:
        blockers.append("User diblokir di BotBlocklist.")

    can_approve = is_actionable and len(blockers) == 0
    can_reject = is_actionable

    primary_package_id = package_ids[0] if package_ids else None
    primary_package_name = package_names[0] if package_names else None
    primary_group_id = package_group_ids[0] if package_group_ids else None

    # Legacy single-package fields for backward compatibility
    legacy_package_id = data.get("package_id")
    legacy_package_name = None
    legacy_group_id = None
    if legacy_package_id is not None:
        pkg = db.get(VipPackage, int(legacy_package_id))
        if pkg:
            legacy_package_name = pkg.nama
            legacy_group_id = int(pkg.group_id) if pkg.group_id else None

    return {
        "user_id": record.user_id,
        "data": data,
        "package_exists": all(package_exists_map.values()) if package_ids else (legacy_package_id is not None),
        "package_name": primary_package_name or legacy_package_name,
        "package_group_id": primary_group_id or legacy_group_id,
        "package_names": package_names,
        "package_group_ids": package_group_ids,
        "user_blocked": user_blocked,
        "current_entitlement_statuses": current_entitlement_statuses,
        "current_entitlement_active_map": current_entitlement_active_map,
        "has_existing_personal_invites": has_existing_personal_invites,
        "existing_invite_valid_map": existing_invite_valid_map,
        # Legacy fields for backward compatibility
        "current_entitlement_status": current_entitlement_statuses.get(primary_package_id) if primary_package_id else (current_entitlement_statuses.get(legacy_package_id) if legacy_package_id else None),
        "current_entitlement_active": current_entitlement_active_map.get(primary_package_id) if primary_package_id else (current_entitlement_active_map.get(legacy_package_id) if legacy_package_id else False),
        "has_existing_personal_invite": has_existing_personal_invites.get(primary_package_id) if primary_package_id else (has_existing_personal_invites.get(legacy_package_id) if legacy_package_id else False),
        "existing_invite_valid": existing_invite_valid_map.get(primary_package_id) if primary_package_id else (existing_invite_valid_map.get(legacy_package_id) if legacy_package_id else False),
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
    package_ids = _get_authoritative_packages(data)
    package_ids = _filter_eligible_packages(package_ids, data)
    is_legacy = _is_legacy_format(data)

    now = datetime.now(timezone.utc)
    telegram_action_ids = []
    personal_invite_link_ids = []
    link_reused_map = {}
    package_details = []

    for package_id in package_ids:
        package = db.get(VipPackage, package_id)
        if not package:
            continue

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

        link_reused_map[package_id] = link_reused
        if personal_invite_link_id:
            personal_invite_link_ids.append(personal_invite_link_id)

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
        telegram_action_ids.append(telegram_action.id)

        package_details.append({
            "package_id": package_id,
            "package_name": package.nama,
            "personal_invite_link_id": personal_invite_link_id,
            "link_reused": link_reused,
            "telegram_action_id": telegram_action.id,
        })

    record.data = {
        **record.data,
        "status": "approved",
        "approved_at": now.isoformat(),
        "approved_by": owner.id,
        "owner_selected_pkgs": package_ids,
    }
    record.updated_at = now

    db.add(
        AuditLog(
            admin_user_id=owner.id,
            action="payment.rejoin.approve",
            resource_type="rejoin_pending",
            resource_id=str(user_id),
            description=(
                f"Rejoin request untuk user {user_id} "
                f"di-approve oleh owner untuk {len(package_ids)} paket."
            ),
            details={
                "user_id": user_id,
                "package_ids": package_ids,
                "package_details": package_details,
                "telegram_action_ids": telegram_action_ids,
            },
        )
    )

    db.commit()
    db.refresh(record)

    # Backward compatibility: include legacy single-package fields
    first_action_id = telegram_action_ids[0] if telegram_action_ids else None
    first_link_id = personal_invite_link_ids[0] if personal_invite_link_ids else None
    first_link_reused = link_reused_map.get(package_ids[0], False) if package_ids else False

    return {
        "user_id": user_id,
        "decision": "approve",
        "status": "approved",
        "message": (
            f"Rejoin request user {user_id} di-approve untuk {len(package_ids)} paket. "
            f"Telegram actions planned: {telegram_action_ids}."
        ),
        # New multi-package fields
        "personal_invite_link_ids": personal_invite_link_ids,
        "telegram_action_ids": telegram_action_ids,
        "link_reused_map": link_reused_map,
        # Legacy single-package fields for backward compatibility
        "personal_invite_link_id": first_link_id,
        "telegram_action_id": first_action_id,
        "link_reused": first_link_reused,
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
    package_ids = _get_authoritative_packages(data)
    package_ids = _filter_eligible_packages(package_ids, data)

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
                "package_ids": package_ids,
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
        # New multi-package fields
        "personal_invite_link_ids": [],
        "telegram_action_ids": [],
        "link_reused_map": {},
        # Legacy single-package fields for backward compatibility
        "personal_invite_link_id": None,
        "telegram_action_id": None,
        "link_reused": False,
    }