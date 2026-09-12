from datetime import (
    datetime,
    timedelta,
    timezone,
)
from typing import Any

from sqlalchemy import (
    or_,
    select,
)
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.models import (
    AuditLog,
    BotBlocklist,
    MemberLink,
    PersonalInviteLink,
    TelegramAction,
    VipEntitlement,
    VipPackage,
)
from app.models.vip_entitlement import (
    entitlement_is_expired,
)
from app.services.telegram_executor import (
    TelegramExecutionError,
    TelegramExecutionResult,
    TelegramExecutor,
)
from app.services.telegram_membership_worker_service import (
    MEMBERSHIP_ACTION_TYPES,
)
from app.services.telegram_worker_service import (
    MAX_TELEGRAM_ACTION_ATTEMPTS,
    complete_processing_action,
    fail_processing_action,
)


DEFAULT_MEMBERSHIP_STALE_SECONDS = 120


class ProductionMembershipWorkerSafetyError(
    Exception
):
    pass


class MembershipActionStaleError(Exception):
    pass


class MembershipDeliveryAmbiguousError(Exception):
    pass


def verify_production_worker_runtime() -> None:
    database_name = engine.url.database

    if not engine.url.drivername.startswith(
        "postgresql"
    ):
        raise ProductionMembershipWorkerSafetyError(
            "Target worker bukan PostgreSQL."
        )

    if settings.app_env != "production":
        raise ProductionMembershipWorkerSafetyError(
            "APP_ENV harus production."
        )

    expected_database = (
        settings
        .payment_import_production_database
        .strip()
    )

    if not expected_database:
        raise ProductionMembershipWorkerSafetyError(
            "Database production belum "
            "dikonfigurasi."
        )

    if database_name != expected_database:
        raise ProductionMembershipWorkerSafetyError(
            "Worker tidak terhubung ke exact "
            "production database."
        )

    if (
        settings.telegram_live_execution
        is not True
    ):
        raise ProductionMembershipWorkerSafetyError(
            "TELEGRAM_LIVE_EXECUTION "
            "harus true."
        )

    if (
        settings
        .telegram_membership_execution_enabled
        is not True
    ):
        raise ProductionMembershipWorkerSafetyError(
            "TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED "
            "harus true."
        )

    if (
        settings.telegram_payment_bot_token
        is None
    ):
        raise ProductionMembershipWorkerSafetyError(
            "Telegram payment bot token "
            "belum tersedia."
        )

    if (
        settings.telegram_payment_expected_bot_id
        <= 0
    ):
        raise ProductionMembershipWorkerSafetyError(
            "TELEGRAM_PAYMENT_EXPECTED_BOT_ID "
            "belum valid."
        )


def claim_next_production_membership_action(
    db: Session,
    *,
    worker_name: str,
) -> TelegramAction | None:
    now = datetime.now(
        timezone.utc
    )

    action = db.scalar(
        select(TelegramAction)
        .where(
            TelegramAction.status
            == "planned",

            TelegramAction.bot_key
            == "payment",

            TelegramAction.action_type.in_(
                MEMBERSHIP_ACTION_TYPES
            ),

            TelegramAction.attempt_count
            < MAX_TELEGRAM_ACTION_ATTEMPTS,

            or_(
                TelegramAction.next_attempt_at
                .is_(None),

                TelegramAction.next_attempt_at
                <= now,
            ),

            TelegramAction.payload.contains(
                {
                    "environment": "production",
                    "execution_enabled": True,
                }
            ),
        )
        .order_by(
            TelegramAction.id.asc()
        )
        .with_for_update(
            skip_locked=True
        )
        .limit(1)
    )

    if action is None:
        return None

    action.status = "processing"
    action.attempt_count += 1
    action.last_error = None
    action.processed_at = None
    action.locked_by = worker_name
    action.locked_at = now
    action.next_attempt_at = None

    payload = dict(
        action.payload or {}
    )

    payload[
        "last_claimed_by"
    ] = worker_name

    payload[
        "last_claimed_at"
    ] = now.isoformat()

    payload[
        "execution_mode"
    ] = "live_production"

    action.payload = payload

    db.flush()

    return action


def recover_stale_production_membership_actions(
    db: Session,
    *,
    worker_name: str,
    stale_after_seconds: int = DEFAULT_MEMBERSHIP_STALE_SECONDS,
) -> list[TelegramAction]:
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=stale_after_seconds)
    actions = list(
        db.scalars(
            select(TelegramAction)
            .where(
                TelegramAction.status == "processing",
                TelegramAction.bot_key == "payment",
                TelegramAction.action_type.in_(MEMBERSHIP_ACTION_TYPES),
                TelegramAction.locked_at.is_not(None),
                TelegramAction.locked_at <= cutoff,
            )
            .order_by(TelegramAction.locked_at.asc())
            .with_for_update(skip_locked=True)
        ).all()
    )

    for action in actions:
        payload = dict(action.payload or {})
        history = list(payload.get("stale_recovery_history", []))
        history.append(
            {
                "recovered_at": now.isoformat(),
                "recovered_by": worker_name,
                "previous_worker": action.locked_by,
                "previous_locked_at": (
                    action.locked_at.isoformat() if action.locked_at else None
                ),
                "attempt_count": action.attempt_count,
            }
        )
        payload["stale_recovery_history"] = history[-20:]
        action.payload = payload
        action.locked_by = None
        action.locked_at = None

        has_started = bool(payload.get("delivery_started_at"))
        has_checkpoint = isinstance(payload.get("delivery_checkpoint"), dict)
        if has_started and not has_checkpoint:
            action.status = "failed"
            action.last_error = (
                "Stale membership delivery memiliki hasil ambigu; "
                "retry otomatis diblokir."
            )
            action.result = {
                "success": False,
                "ambiguous_delivery": True,
                "manual_recovery_required": True,
                "telegram_api_called": True,
            }
            action.processed_at = now
        elif action.attempt_count >= MAX_TELEGRAM_ACTION_ATTEMPTS and not has_checkpoint:
            action.status = "failed"
            action.last_error = "Stale membership action mencapai retry limit."
            action.result = {
                "success": False,
                "ambiguous_delivery": False,
                "retry_limit_reached": True,
                "telegram_api_called": False,
            }
            action.processed_at = now
        else:
            action.status = "planned"
            action.last_error = "Recovered from stale membership worker lock."
            action.result = None
            action.processed_at = None
        action.next_attempt_at = None

    db.flush()
    return actions


def validate_production_membership_action(
    action: TelegramAction,
) -> None:
    payload = dict(
        action.payload or {}
    )

    if action.bot_key != "payment":
        raise TelegramExecutionError(
            "Production worker hanya "
            "menerima bot payment."
        )

    if (
        action.action_type
        not in MEMBERSHIP_ACTION_TYPES
    ):
        raise TelegramExecutionError(
            "Action type bukan membership."
        )

    if (
        payload.get("environment")
        != "production"
    ):
        raise TelegramExecutionError(
            "Action bukan environment production."
        )

    if (
        payload.get("execution_enabled")
        is not True
    ):
        raise TelegramExecutionError(
            "execution_enabled harus true."
        )

    if action.package_id is None:
        raise TelegramExecutionError(
            "package_id tidak tersedia."
        )

    if action.chat_id is None:
        raise TelegramExecutionError(
            "chat_id tidak tersedia."
        )

    expected_membership_action = (
        "revoke"
        if action.action_type
        == "membership_revoke"
        else "restore"
    )

    if (
        action.membership_action
        != expected_membership_action
    ):
        raise TelegramExecutionError(
            "membership_action tidak cocok "
            "dengan action_type."
        )


def _payload_ids(payload: dict[str, Any], key: str) -> set[int]:
    raw_ids = payload.get(key, [])
    if not isinstance(raw_ids, list):
        raise ProductionMembershipWorkerSafetyError(
            f"{key} membership action tidak valid."
        )
    try:
        return {int(item) for item in raw_ids}
    except (TypeError, ValueError) as exc:
        raise ProductionMembershipWorkerSafetyError(
            f"{key} membership action tidak valid."
        ) from exc


def _require_execution_gates(action: TelegramAction) -> None:
    payload = dict(action.payload or {})
    if payload.get("environment") != settings.app_env:
        raise ProductionMembershipWorkerSafetyError(
            "Membership action bukan environment runtime yang aktif."
        )
    if settings.app_env != "production":
        raise ProductionMembershipWorkerSafetyError(
            "APP_ENV harus production."
        )
    if settings.telegram_live_execution is not True:
        raise ProductionMembershipWorkerSafetyError(
            "Telegram live execution diblokir oleh TELEGRAM_LIVE_EXECUTION=false."
        )
    if settings.telegram_membership_execution_enabled is not True:
        raise ProductionMembershipWorkerSafetyError(
            "Membership delivery diblokir oleh "
            "TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED=false."
        )
    if payload.get("execution_enabled") is not True:
        raise ProductionMembershipWorkerSafetyError(
            "Membership action memiliki execution_enabled != true."
        )


def _load_and_validate_current_state(
    db: Session,
    *,
    action_id: int,
    worker_name: str,
) -> TelegramAction:
    action = db.scalar(
        select(TelegramAction)
        .where(TelegramAction.id == action_id)
        .with_for_update()
    )
    if action is None:
        raise ProductionMembershipWorkerSafetyError(
            "Telegram membership action tidak ditemukan."
        )
    if action.status != "processing" or action.locked_by != worker_name:
        raise ProductionMembershipWorkerSafetyError(
            "Membership action tidak dimiliki worker aktif."
        )

    validate_production_membership_action(action)
    _require_execution_gates(action)
    payload = dict(action.payload or {})

    package = db.scalar(
        select(VipPackage)
        .where(VipPackage.id == action.package_id)
        .with_for_update()
    )
    if package is None:
        raise MembershipActionStaleError("Package target sudah tidak tersedia.")
    if not package.group_id or package.group_id != action.chat_id:
        raise MembershipActionStaleError(
            "Target group package berubah atau tidak valid."
        )

    entitlements = list(
        db.scalars(
            select(VipEntitlement)
            .where(
                VipEntitlement.user_id == action.user_id,
                VipEntitlement.package_id == action.package_id,
            )
            .with_for_update()
        ).all()
    )
    member_links = list(
        db.scalars(
            select(MemberLink)
            .where(
                MemberLink.user_id == action.user_id,
                MemberLink.package_id == action.package_id,
            )
            .with_for_update()
        ).all()
    )
    blocked = db.scalar(
        select(BotBlocklist)
        .where(
            BotBlocklist.user_id == action.user_id,
            BotBlocklist.is_blocked.is_(True),
        )
        .with_for_update()
    )

    entitlement_ids = _payload_ids(payload, "entitlement_ids")
    member_link_ids = _payload_ids(payload, "member_link_ids")
    entitlement_by_id = {item.id: item for item in entitlements}
    member_link_by_id = {item.id: item for item in member_links}
    if not entitlement_ids.issubset(entitlement_by_id):
        raise MembershipActionStaleError(
            "Identity entitlement action tidak cocok dengan state terbaru."
        )
    if not member_link_ids.issubset(member_link_by_id):
        raise MembershipActionStaleError(
            "Identity member link action tidak cocok dengan state terbaru."
        )

    now = datetime.now(timezone.utc)
    if action.action_type == "membership_restore":
        if blocked is not None:
            raise MembershipActionStaleError(
                "Restore dibatalkan karena user berada di blocklist."
            )
        if any(entitlement_is_expired(item, reference_time=now) for item in entitlements):
            raise MembershipActionStaleError(
                "Restore dibatalkan karena entitlement sudah kedaluwarsa."
            )
        if not entitlements or any(item.status != "active" for item in entitlements):
            raise MembershipActionStaleError(
                "Restore dibatalkan karena state entitlement tidak lagi aktif."
            )
        if any(item.status != "Aktif" for item in member_links):
            raise MembershipActionStaleError(
                "Restore dibatalkan karena member link tidak lagi aktif."
            )
    else:
        if any(item.status == "active" for item in entitlements):
            raise MembershipActionStaleError(
                "Revoke dibatalkan karena entitlement telah aktif kembali."
            )
        if any(item.status == "Aktif" for item in member_links):
            raise MembershipActionStaleError(
                "Revoke dibatalkan karena member link telah aktif kembali."
            )
        if not entitlement_ids and not member_link_ids:
            raise MembershipActionStaleError(
                "Revoke action tidak lagi memiliki state yang harus direvoke."
            )

    return action


def _cancel_stale_action(
    db: Session,
    *,
    action_id: int,
    worker_name: str,
    reason: str,
) -> dict[str, Any]:
    action = db.scalar(
        select(TelegramAction)
        .where(TelegramAction.id == action_id)
        .with_for_update()
    )
    if action is None:
        raise ProductionMembershipWorkerSafetyError(
            "Telegram membership action tidak ditemukan."
        )
    if action.status != "processing" or action.locked_by != worker_name:
        raise ProductionMembershipWorkerSafetyError(
            "Membership action tidak dimiliki worker aktif."
        )

    now = datetime.now(timezone.utc)
    action.status = "cancelled"
    action.last_error = reason
    action.result = {
        "success": False,
        "stale_action": True,
        "reason": reason,
        "telegram_api_called": False,
        "worker": worker_name,
        "cancelled_at": now.isoformat(),
    }
    action.processed_at = now
    action.locked_by = None
    action.locked_at = None
    action.next_attempt_at = None
    db.add(
        AuditLog(
            admin_user_id=action.created_by,
            action="payment.membership.worker.cancel_stale",
            resource_type="telegram_action",
            resource_id=str(action.id),
            description=f"Membership action #{action.id} dibatalkan: {reason}",
            details={
                "telegram_action_id": action.id,
                "user_id": action.user_id,
                "package_id": action.package_id,
                "reason": reason,
                "telegram_api_called": False,
            },
        )
    )
    db.commit()
    return {
        "action_id": action.id,
        "action_status": "cancelled",
        "reason": reason,
        "telegram_api_called": False,
    }


def _fail_action(
    db: Session,
    *,
    action_id: int,
    worker_name: str,
    error: Exception,
    ambiguous: bool,
) -> None:
    fail_processing_action(
        db,
        action_id=action_id,
        worker_name=worker_name,
        error_message=str(error),
        result={
            "success": False,
            "telegram_api_called": ambiguous,
            "ambiguous_delivery": ambiguous,
            "manual_recovery_required": ambiguous,
        },
    )
    db.commit()


def execute_claimed_production_membership_action(
    db: Session,
    *,
    action_id: int,
    worker_name: str,
    executor: TelegramExecutor,
) -> dict[str, Any]:
    try:
        action = _load_and_validate_current_state(
            db,
            action_id=action_id,
            worker_name=worker_name,
        )
        payload = dict(action.payload or {})
        checkpoint = payload.get("delivery_checkpoint")
        if payload.get("delivery_started_at") and not isinstance(checkpoint, dict):
            raise MembershipDeliveryAmbiguousError(
                "Membership delivery telah dimulai tanpa checkpoint; "
                "retry otomatis diblokir."
            )
        if checkpoint is None:
            payload["delivery_started_at"] = datetime.now(timezone.utc).isoformat()
            action.payload = payload
            db.commit()
    except MembershipActionStaleError as exc:
        db.rollback()
        return _cancel_stale_action(
            db,
            action_id=action_id,
            worker_name=worker_name,
            reason=str(exc),
        )
    except MembershipDeliveryAmbiguousError as exc:
        db.rollback()
        _fail_action(
            db,
            action_id=action_id,
            worker_name=worker_name,
            error=exc,
            ambiguous=True,
        )
        raise
    except Exception as exc:
        db.rollback()
        _fail_action(
            db,
            action_id=action_id,
            worker_name=worker_name,
            error=exc,
            ambiguous=False,
        )
        raise

    if checkpoint is None:
        try:
            action = _load_and_validate_current_state(
                db,
                action_id=action_id,
                worker_name=worker_name,
            )
            execution_result = execute_production_membership_action(
                action=action,
                executor=executor,
            )
            if not execution_result.success:
                raise MembershipDeliveryAmbiguousError(
                    "Membership delivery parsial gagal; "
                    "retry otomatis diblokir."
                )
            payload = dict(action.payload or {})
            checkpoint = {
                "recorded_at": datetime.now(timezone.utc).isoformat(),
                "operation": execution_result.operation,
                "chat_id": action.chat_id,
                "user_id": action.user_id,
                "package_id": action.package_id,
            }
            if execution_result.details.get("invite_link"):
                checkpoint["invite_link"] = execution_result.details["invite_link"]
            if execution_result.details.get("personal_invite_persist_required"):
                invite_link_url = execution_result.details.get("invite_link", "")
                existing_invite = db.scalar(
                    select(PersonalInviteLink).where(
                        PersonalInviteLink.user_id == action.user_id,
                        PersonalInviteLink.package_id == action.package_id,
                    ).limit(1)
                )
                if existing_invite is None and invite_link_url:
                    telegram_name = f"vm-u{action.user_id}-p{action.package_id}"[:32]
                    new_invite = PersonalInviteLink(
                        user_id=action.user_id,
                        package_id=action.package_id,
                        chat_id=action.chat_id,
                        invite_link=invite_link_url,
                        telegram_name=telegram_name,
                        creates_join_request=True,
                        is_retired=False,
                        created_by=action.created_by,
                        source="rejoin_worker",
                    )
                    db.add(new_invite)
                    db.flush()
                    checkpoint["personal_invite_link_id"] = new_invite.id
                elif existing_invite is not None:
                    checkpoint["personal_invite_link_id"] = existing_invite.id
            payload["delivery_checkpoint"] = checkpoint
            action.payload = payload
        except MembershipActionStaleError as exc:
            db.rollback()
            return _cancel_stale_action(
                db,
                action_id=action_id,
                worker_name=worker_name,
                reason=str(exc),
            )
        except Exception as exc:
            db.rollback()
            _fail_action(
                db,
                action_id=action_id,
                worker_name=worker_name,
                error=exc,
                ambiguous=True,
            )
            raise MembershipDeliveryAmbiguousError(
                "Membership delivery ambigu; retry otomatis diblokir."
            ) from exc
    else:
        execution_result = None

    try:
        action = _load_and_validate_current_state(
            db,
            action_id=action_id,
            worker_name=worker_name,
        )
        checkpoint = dict(action.payload or {}).get("delivery_checkpoint")
        if not isinstance(checkpoint, dict):
            raise ProductionMembershipWorkerSafetyError(
                "Membership delivery checkpoint tidak tersedia."
            )
        result = (
            execution_result.to_dict()
            if execution_result is not None
            else {
                "success": True,
                "execution_mode": "live_production",
                "telegram_api_called": False,
                "message": "Delivery checkpoint diselesaikan tanpa pengiriman ulang.",
                "details": {},
            }
        )
        result["delivery_checkpoint"] = checkpoint
        complete_processing_action(
            db,
            action_id=action.id,
            worker_name=worker_name,
            result=result,
        )
        db.add(
            AuditLog(
                admin_user_id=action.created_by,
                action="payment.membership.worker.deliver",
                resource_type="telegram_action",
                resource_id=str(action.id),
                description=f"Membership action #{action.id} selesai dikirim.",
                details={
                    "telegram_action_id": action.id,
                    "action_type": action.action_type,
                    "user_id": action.user_id,
                    "package_id": action.package_id,
                    "chat_id": action.chat_id,
                    "delivery_checkpoint": checkpoint,
                },
            )
        )
        db.commit()
        return {
            "action_id": action.id,
            "action_status": "completed",
            "action_type": action.action_type,
            "telegram_api_called": execution_result is not None,
            "delivery_checkpoint": checkpoint,
        }
    except Exception as exc:
        db.rollback()
        _fail_action(
            db,
            action_id=action_id,
            worker_name=worker_name,
            error=exc,
            ambiguous=execution_result is not None,
        )
        if execution_result is not None:
            raise MembershipDeliveryAmbiguousError(
                "Membership delivery berhasil tetapi checkpoint atau "
                "finalisasi gagal disimpan."
            ) from exc
        raise


def execute_production_membership_action(
    *,
    action: TelegramAction,
    executor: TelegramExecutor,
) -> TelegramExecutionResult:
    validate_production_membership_action(
        action
    )

    payload = dict(
        action.payload or {}
    )

    if (
        action.action_type
        == "membership_revoke"
    ):
        return executor.revoke_membership(
            bot_key=action.bot_key,
            user_id=action.user_id,
            chat_id=action.chat_id,
            package_id=action.package_id,
            payload=payload,
        )

    unban_result = executor.restore_membership(
        bot_key=action.bot_key,
        user_id=action.user_id,
        chat_id=action.chat_id,
        package_id=action.package_id,
        payload=payload,
    )

    if not unban_result.success:
        return unban_result

    is_rejoin = payload.get("source") == "rejoin_approve"
    if not is_rejoin:
        return unban_result

    package_id = int(action.package_id)
    chat_id = int(action.chat_id)
    user_id = action.user_id
    package_name = payload.get("package_name", "")

    try:
        invite_result = executor.provision_invite_link(
            bot_key=action.bot_key,
            user_id=user_id,
            chat_id=chat_id,
            package_id=package_id,
            package_name=package_name,
        )
    except Exception as exc:
        return TelegramExecutionResult(
            success=False,
            operation="provision_invite_link",
            execution_mode=unban_result.execution_mode,
            telegram_api_called=False,
            message=f"Gagal membuat invite link: {exc}",
            details={
                "unban_result": unban_result.to_dict(),
                "error": str(exc),
                "step": "provision_invite_link",
            },
        )

    if not invite_result.success:
        return TelegramExecutionResult(
            success=False,
            operation="provision_invite_link",
            execution_mode=invite_result.execution_mode,
            telegram_api_called=invite_result.telegram_api_called,
            message=invite_result.message,
            details={
                "unban_result": unban_result.to_dict(),
                "invite_result": invite_result.to_dict(),
            },
        )

    invite_link = invite_result.details.get("invite_link", "")

    try:
        message_result = executor.send_invite_link_message(
            bot_key=action.bot_key,
            user_id=user_id,
            chat_id=chat_id,
            invite_link=invite_link,
            package_name=package_name,
        )
    except Exception as exc:
        return TelegramExecutionResult(
            success=False,
            operation="send_invite_link_message",
            execution_mode=unban_result.execution_mode,
            telegram_api_called=False,
            message=f"Gagal mengirim invite link: {exc}",
            details={
                "unban_result": unban_result.to_dict(),
                "invite_result": invite_result.to_dict(),
                "error": str(exc),
                "step": "send_invite_link_message",
            },
        )

    if not message_result.success:
        return TelegramExecutionResult(
            success=False,
            operation="send_invite_link_message",
            execution_mode=message_result.execution_mode,
            telegram_api_called=message_result.telegram_api_called,
            message=message_result.message,
            details={
                "unban_result": unban_result.to_dict(),
                "invite_result": invite_result.to_dict(),
                "message_result": message_result.to_dict(),
            },
        )

    return TelegramExecutionResult(
        success=True,
        operation="rejoin_full_delivery",
        execution_mode=unban_result.execution_mode,
        telegram_api_called=True,
        message=(
            f"Rejoin delivery selesai: unban + "
            f"invite link + pesan terkirim."
        ),
        details={
            "unban_result": unban_result.to_dict(),
            "invite_result": invite_result.to_dict(),
            "message_result": message_result.to_dict(),
            "invite_link": invite_link,
            "personal_invite_persist_required": True,
        },
    )
