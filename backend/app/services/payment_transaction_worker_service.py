from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import html
from typing import Any, Literal

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.models import (
    AuditLog,
    PaymentTransaction,
    TelegramAction,
    TransactionItem,
    VipPackage,
)
from app.services.payment_entitlement_grant_service import (
    APPROVABLE_PACKAGE_TYPES,
    grant_transaction_entitlements,
)
from app.services.payment_manual_operations_service import (
    complete_manual_claim_for_transaction,
)
from app.services.payment_personal_invite_service import provision_personal_invite
from app.services.payment_promo_finalization_service import (
    consume_transaction_promo,
    release_transaction_promo,
)
from app.services.payment_transaction_staging_guard import (
    configured_staging_identity,
)
from app.services.telegram_api_client import TelegramApiClient
from app.services.telegram_worker_service import (
    DEFAULT_STALE_SECONDS,
    MAX_TELEGRAM_ACTION_ATTEMPTS,
)


TRANSACTION_ACTION_TYPES = (
    "payment_transaction_approve",
    "payment_transaction_reject",
)

ANNOUNCEMENT_ICON = '<tg-emoji emoji-id="5424818078833715060">📣</tg-emoji>'
WARNING_ICON = '<tg-emoji emoji-id="5445331903496332384">❗️</tg-emoji>'


class PaymentTransactionWorkerError(Exception):
    pass


class PaymentTransactionWorkerSafetyError(PaymentTransactionWorkerError):
    pass


class PaymentTransactionAmbiguousDeliveryError(PaymentTransactionWorkerError):
    pass


@dataclass(frozen=True)
class TransactionBundle:
    transaction: PaymentTransaction
    items: list[TransactionItem]
    packages: list[VipPackage]


def _csv_values(raw: str) -> set[str]:
    return {value.strip() for value in str(raw or "").split(",") if value.strip()}


def _validate_staging_target(
    bundle: TransactionBundle,
    action: TelegramAction,
) -> None:
    payload = dict(action.payload or {})
    allowed_users = _csv_values(settings.telegram_transaction_staging_user_ids)
    allowed_packages = _csv_values(settings.telegram_transaction_staging_package_ids)
    allowed_chats = _csv_values(settings.telegram_transaction_staging_chat_ids)
    allowed_links = _csv_values(settings.telegram_transaction_staging_static_links)
    tx = bundle.transaction
    if int(payload.get("transaction_id", 0)) != int(tx.id):
        raise PaymentTransactionWorkerSafetyError(
            "Transaction identity berubah setelah decision diantrikan."
        )
    if (payload.get("transaction_code") or "").strip() != (tx.transaction_code or "").strip():
        raise PaymentTransactionWorkerSafetyError(
            "Transaction code berubah setelah decision diantrikan."
        )
    package_ids = sorted({int(item.package_id) for item in bundle.items})
    payload_package_ids = sorted({int(value) for value in payload.get("package_ids", [])})
    if str(tx.user_id) not in allowed_users or tx.user_id != action.user_id:
        raise PaymentTransactionWorkerSafetyError(
            "Target staging user tidak cocok dengan allowlist."
        )
    if not allowed_packages or any(str(package_id) not in allowed_packages for package_id in package_ids):
        raise PaymentTransactionWorkerSafetyError(
            "Target staging package tidak cocok dengan allowlist."
        )
    if payload_package_ids != package_ids:
        raise PaymentTransactionWorkerSafetyError(
            "Package transaksi berubah setelah decision diantrikan."
        )
    package_map = {int(package.id): package for package in bundle.packages}
    for package_id in package_ids:
        package = package_map.get(package_id)
        if package is None:
            raise PaymentTransactionWorkerSafetyError("Package staging tidak ditemukan.")
        static_link = (package.link or "").strip()
        if static_link:
            if static_link not in allowed_links:
                raise PaymentTransactionWorkerSafetyError(
                    "Static link staging tidak cocok dengan allowlist."
                )
            continue
        if package.group_id is None or int(package.group_id) == 0:
            raise PaymentTransactionWorkerSafetyError(
                "Package staging tidak memiliki group_id valid."
            )
        if str(int(package.group_id)) not in allowed_chats:
            raise PaymentTransactionWorkerSafetyError(
                "Group staging tidak cocok dengan allowlist."
            )


def load_transaction_bundle(
    db: Session,
    *,
    transaction_id: int,
    for_update: bool = False,
    lock_related: bool = False,
    require_items: bool = True,
) -> TransactionBundle:
    query = select(PaymentTransaction).where(PaymentTransaction.id == transaction_id)
    if for_update:
        query = query.with_for_update()
    transaction = db.scalar(query)
    if transaction is None:
        raise PaymentTransactionWorkerError("Transaksi tidak ditemukan.")

    code = (transaction.transaction_code or "").strip()
    if not code:
        raise PaymentTransactionWorkerError("Transaction code tidak tersedia.")

    item_query = (
        select(TransactionItem)
        .where(TransactionItem.transaction_code == code)
        .order_by(TransactionItem.id.asc())
    )
    if lock_related:
        item_query = item_query.with_for_update()
    items = list(db.scalars(item_query).all())
    if require_items and not items:
        raise PaymentTransactionWorkerError(
            "transaction_items kosong; fuzzy package mapping tidak diperbolehkan."
        )

    package_ids = sorted({int(item.package_id) for item in items})
    package_query = select(VipPackage).where(VipPackage.id.in_(package_ids))
    if lock_related:
        package_query = package_query.with_for_update()
    packages = list(db.scalars(package_query).all())
    package_map = {int(package.id): package for package in packages}
    missing = [package_id for package_id in package_ids if package_id not in package_map]
    if missing:
        raise PaymentTransactionWorkerError(
            "Package transaksi tidak ditemukan: " + ", ".join(str(value) for value in missing)
        )

    return TransactionBundle(transaction=transaction, items=items, packages=packages)



@dataclass(frozen=True)
class TransactionRecoveryReadiness:
    action_id: int
    transaction_id: int
    decision: Literal["approve", "reject"]
    ambiguous_delivery: bool
    can_manual_recover: bool
    blockers: list[str]


def build_transaction_recovery_readiness(
    action: TelegramAction,
) -> TransactionRecoveryReadiness:
    blockers: list[str] = []

    if action.action_type not in TRANSACTION_ACTION_TYPES:
        raise PaymentTransactionWorkerError(
            "Action bukan transaction decision action."
        )

    decision: Literal["approve", "reject"] = (
        "approve"
        if action.action_type == "payment_transaction_approve"
        else "reject"
    )

    payload = dict(action.payload or {})
    result = dict(action.result or {})

    try:
        transaction_id = int(payload["transaction_id"])
    except (KeyError, TypeError, ValueError) as exc:
        raise PaymentTransactionWorkerError(
            "transaction_id action tidak valid."
        ) from exc

    if transaction_id <= 0:
        raise PaymentTransactionWorkerError(
            "transaction_id action tidak valid."
        )

    ambiguous_delivery = (
        result.get("ambiguous_delivery") is True
        or (
            bool(payload.get("delivery_started_at"))
            and not payload.get("delivery_checkpoint")
        )
    )

    if action.status != "failed":
        blockers.append(
            "Action harus berstatus failed."
        )

    if not ambiguous_delivery:
        blockers.append(
            "Action tidak memiliki ambiguous Telegram delivery."
        )

    return TransactionRecoveryReadiness(
        action_id=int(action.id),
        transaction_id=transaction_id,
        decision=decision,
        ambiguous_delivery=ambiguous_delivery,
        can_manual_recover=not blockers,
        blockers=blockers,
    )



def recover_ambiguous_transaction_action(
    db: Session,
    *,
    action_id: int,
    recovered_by: int,
    resolution: Literal["DELIVERED", "NOT_DELIVERED"],
    reason: str,
    telegram_message_id: int | None = None,
    telegram_chat_id: int | None = None,
    expected_environment: Literal["production", "staging"] = "production",
) -> TelegramAction:
    action = db.scalar(
        select(TelegramAction)
        .where(TelegramAction.id == action_id)
        .with_for_update()
    )
    if action is None:
        raise PaymentTransactionWorkerError("Telegram action tidak ditemukan.")
    readiness = build_transaction_recovery_readiness(action)
    if not readiness.can_manual_recover:
        raise PaymentTransactionWorkerError(
            "Manual transaction recovery diblokir. " + " ".join(readiness.blockers)
        )
    validate_transaction_action(action, expected_environment=expected_environment)
    clean_reason = reason.strip()
    if not 3 <= len(clean_reason) <= 500:
        raise PaymentTransactionWorkerError("Alasan manual recovery harus 3-500 karakter.")
    payload = dict(action.payload or {})
    # A durable checkpoint contradicts an ambiguous/no-checkpoint recovery.
    if payload.get("delivery_checkpoint"):
        raise PaymentTransactionWorkerError("Delivery checkpoint sudah tersedia; recovery diblokir.")
    if resolution == "DELIVERED":
        if type(telegram_message_id) is not int or telegram_message_id <= 0:
            raise PaymentTransactionWorkerError("telegram_message_id wajib positif untuk DELIVERED.")
        if type(telegram_chat_id) is not int or telegram_chat_id <= 0:
            raise PaymentTransactionWorkerError("telegram_chat_id wajib positif untuk DELIVERED.")
    elif resolution == "NOT_DELIVERED":
        if action.attempt_count >= MAX_TELEGRAM_ACTION_ATTEMPTS:
            raise PaymentTransactionWorkerError("Retry limit tercapai; NOT_DELIVERED diblokir.")
    else:
        raise PaymentTransactionWorkerError("Resolution manual recovery tidak didukung.")

    tx = db.scalar(
        select(PaymentTransaction)
        .where(PaymentTransaction.id == readiness.transaction_id)
        .with_for_update()
    )
    if tx is None:
        raise PaymentTransactionWorkerError("Transaksi tidak ditemukan.")
    if expected_environment == "staging":
        _validate_staging_target(
            load_transaction_bundle(
                db,
                transaction_id=readiness.transaction_id,
                for_update=False,
            ),
            action,
        )
    if tx.user_id is None or tx.user_id != action.user_id:
        raise PaymentTransactionWorkerError("user_id action berbeda dengan transaksi.")
    code = (tx.transaction_code or "").strip()
    if not code or code != (payload.get("transaction_code") or "").strip():
        raise PaymentTransactionWorkerError("Transaction code berbeda dengan transaksi.")
    if resolution == "DELIVERED" and telegram_chat_id != tx.user_id:
        raise PaymentTransactionWorkerError("telegram_chat_id berbeda dengan penerima transaksi.")
    if readiness.decision == "approve":
        if tx.status != "processing":
            raise PaymentTransactionWorkerError("Recovery approval membutuhkan transaksi processing.")
    elif tx.status != "rejected" or payload.get("decision_finalized") is not True:
        raise PaymentTransactionWorkerError("Recovery reject membutuhkan keputusan rejected yang final.")

    now = datetime.now(timezone.utc)
    history_entry = {
        "recovered_at": now.isoformat(),
        "recovered_by": recovered_by,
        "resolution": resolution,
        "reason": clean_reason,
        "previous_status": action.status,
        "previous_transaction_status": tx.status,
        "attempt_count": action.attempt_count,
        "previous_result": dict(action.result or {}),
        "previous_delivery_started_at": payload.get("delivery_started_at"),
    }
    history = list(payload.get("manual_recovery_history", []))
    if resolution == "DELIVERED":
        payload["delivery_checkpoint"] = {
            "recorded_at": now.isoformat(),
            "message_id": telegram_message_id,
            "chat_id": telegram_chat_id,
            "manual_recovery": True,
            "recovered_by": recovered_by,
            "reason": clean_reason,
        }
        # One owner-authorized finalization claim, even at the delivery retry cap.
        # Consumed by claim; never grants another Telegram delivery attempt.
        payload["manual_finalization_pending"] = True
        history_entry.update(
            telegram_message_id=telegram_message_id,
            telegram_chat_id=telegram_chat_id,
        )
    else:
        payload.pop("delivery_started_at", None)
        payload.pop("delivery_checkpoint", None)
        payload.pop("manual_finalization_pending", None)
        if readiness.decision == "approve":
            tx.status = "pending"
        # Reject decision/promo finalization is preserved; only notification retries.
    history_entry["new_transaction_status"] = tx.status
    history.append(history_entry)
    payload["manual_recovery_history"] = history[-20:]
    payload["manual_recovery_last"] = {
        "recovered_at": now.isoformat(),
        "recovered_by": recovered_by,
        "resolution": resolution,
    }
    action.payload = payload
    action.status = "planned"
    action.last_error = None
    action.result = None
    action.processed_at = None
    action.locked_by = None
    action.locked_at = None
    action.next_attempt_at = None
    # Caller commits recovery and AuditLog together.
    db.flush()
    return action


def validate_transaction_action(
    action: TelegramAction,
    *,
    expected_environment: Literal["production", "staging"] = "production",
) -> Literal["approve", "reject"]:
    if action.bot_key != "payment":
        raise PaymentTransactionWorkerSafetyError("Action bukan milik payment bot.")
    if action.action_type not in TRANSACTION_ACTION_TYPES:
        raise PaymentTransactionWorkerSafetyError("Action type transaction tidak didukung.")

    payload = dict(action.payload or {})
    if payload.get("contract_version") != 2:
        raise PaymentTransactionWorkerSafetyError("Contract transaction action bukan version 2.")
    if payload.get("worker_ready") is not True:
        raise PaymentTransactionWorkerSafetyError("worker_ready harus true.")
    if payload.get("execution_enabled") is not True:
        raise PaymentTransactionWorkerSafetyError("execution_enabled harus true.")
    if payload.get("environment") != expected_environment:
        raise PaymentTransactionWorkerSafetyError(
            f"Action bukan environment {expected_environment}."
        )
    if expected_environment == "staging":
        if payload.get("staging_target_validated") is not True:
            raise PaymentTransactionWorkerSafetyError("Target staging belum tervalidasi.")
        if settings.telegram_live_execution is not True:
            raise PaymentTransactionWorkerSafetyError(
                "TELEGRAM_LIVE_EXECUTION harus true untuk staging."
            )
        if settings.telegram_transaction_staging_execution_enabled is not True:
            raise PaymentTransactionWorkerSafetyError(
                "TELEGRAM_TRANSACTION_STAGING_EXECUTION_ENABLED harus true."
            )

    decision = payload.get("decision")
    expected = "approve" if action.action_type.endswith("approve") else "reject"
    if decision != expected:
        raise PaymentTransactionWorkerSafetyError("Decision payload tidak cocok dengan action type.")
    return expected


def _claim_next_transaction_action(
    db: Session,
    *,
    worker_name: str,
    environment: Literal["production", "staging"],
) -> TelegramAction | None:
    now = datetime.now(timezone.utc)
    stale_cutoff = now - timedelta(
        seconds=DEFAULT_STALE_SECONDS
    )
    required_payload = {
        "environment": environment,
        "execution_enabled": True,
        "worker_ready": True,
        "contract_version": 2,
    }
    if environment == "staging":
        required_payload["staging_target_validated"] = True

    planned_candidate = and_(
        TelegramAction.status == "planned",
        or_(
            TelegramAction.attempt_count
            < MAX_TELEGRAM_ACTION_ATTEMPTS,
            TelegramAction.payload.contains(
                {
                    "manual_finalization_pending": True,
                    "delivery_checkpoint": {
                        "manual_recovery": True,
                    },
                }
            ),
        ),
        or_(
            TelegramAction.next_attempt_at.is_(None),
            TelegramAction.next_attempt_at <= now,
        ),
    )

    stale_manual_finalization_candidate = and_(
        TelegramAction.status == "processing",
        TelegramAction.attempt_count
        >= MAX_TELEGRAM_ACTION_ATTEMPTS,
        TelegramAction.locked_at.is_not(None),
        TelegramAction.locked_at <= stale_cutoff,
        TelegramAction.payload.contains(
            {
                "delivery_checkpoint": {
                    "manual_recovery": True,
                },
            }
        ),
    )

    action = db.scalar(
        select(TelegramAction)
        .where(
            TelegramAction.bot_key == "payment",
            TelegramAction.action_type.in_(
                TRANSACTION_ACTION_TYPES
            ),
            or_(
                planned_candidate,
                stale_manual_finalization_candidate,
            ),
            TelegramAction.payload.contains(required_payload),
        )
        .order_by(TelegramAction.id.asc())
        .with_for_update(skip_locked=True)
        .limit(1)
    )

    if action is None:
        return None

    stale_manual_finalization = (
        action.status == "processing"
    )

    payload = dict(action.payload or {})

    manual_finalization_pending = (
        payload.pop(
            "manual_finalization_pending",
            False,
        )
        is True
    )

    finalization_only = (
        manual_finalization_pending
        or stale_manual_finalization
    )

    if finalization_only:
        checkpoint = (
            payload.get("delivery_checkpoint")
            or {}
        )

        if (
            checkpoint.get("manual_recovery") is not True
            or type(checkpoint.get("message_id")) is not int
            or checkpoint["message_id"] <= 0
            or checkpoint.get("chat_id") != action.user_id
        ):
            raise PaymentTransactionWorkerSafetyError(
                "Manual finalization checkpoint tidak valid."
            )

    action.status = "processing"

    if not finalization_only:
        action.attempt_count += 1

    action.last_error = None
    action.processed_at = None
    action.locked_by = worker_name
    action.locked_at = now
    action.next_attempt_at = None

    payload["last_claimed_by"] = worker_name
    payload["last_claimed_at"] = now.isoformat()

    action.payload = payload

    db.flush()

    return action


def claim_next_production_transaction_action(
    db: Session,
    *,
    worker_name: str,
) -> TelegramAction | None:
    return _claim_next_transaction_action(
        db, worker_name=worker_name, environment="production"
    )


def claim_next_staging_transaction_action(
    db: Session,
    *,
    worker_name: str,
) -> TelegramAction | None:
    return _claim_next_transaction_action(
        db, worker_name=worker_name, environment="staging"
    )


def _set_action_payload_fields(db: Session, action_id: int, **fields: Any) -> TelegramAction:
    action = db.scalar(
        select(TelegramAction)
        .where(TelegramAction.id == action_id)
        .with_for_update()
    )
    if action is None:
        raise PaymentTransactionWorkerError("Telegram action tidak ditemukan.")
    payload = dict(action.payload or {})
    payload.update(fields)
    action.payload = payload
    db.flush()
    return action


def _transaction_id(action: TelegramAction) -> int:
    try:
        transaction_id = int((action.payload or {})["transaction_id"])
    except (KeyError, TypeError, ValueError) as exc:
        raise PaymentTransactionWorkerError("transaction_id action tidak valid.") from exc
    if transaction_id <= 0:
        raise PaymentTransactionWorkerError("transaction_id action tidak valid.")
    return transaction_id


def validate_approval_snapshot(
    bundle: TransactionBundle,
    action: TelegramAction,
) -> None:
    tx = bundle.transaction
    payload = dict(action.payload or {})
    if tx.user_id != action.user_id:
        raise PaymentTransactionWorkerError("user_id action berbeda dengan transaksi.")
    if (tx.package_type or "").strip().lower() not in APPROVABLE_PACKAGE_TYPES:
        raise PaymentTransactionWorkerError(
            "package_type transaksi tidak didukung oleh approval Payment Bot."
        )
    if (payload.get("transaction_code") or "").strip() != (tx.transaction_code or "").strip():
        raise PaymentTransactionWorkerError(
            "Transaction code berubah setelah decision diantrikan."
        )
    expected_package_ids = sorted({int(value) for value in payload.get("package_ids", [])})
    actual_package_ids = sorted({int(item.package_id) for item in bundle.items})
    if expected_package_ids != actual_package_ids:
        raise PaymentTransactionWorkerError(
            "transaction_items berubah setelah decision diantrikan; approval diblokir."
        )


def _claim_transaction_processing(
    db: Session,
    action: TelegramAction,
    *,
    expected_environment: Literal["production", "staging"] = "production",
) -> TransactionBundle:
    bundle = load_transaction_bundle(db, transaction_id=_transaction_id(action), for_update=True)
    tx = bundle.transaction
    payload = dict(action.payload or {})
    validate_approval_snapshot(bundle, action)
    if expected_environment == "staging":
        _validate_staging_target(bundle, action)
    if tx.status == "pending":
        tx.status = "processing"
        db.flush()
        return bundle
    if tx.status == "processing" and payload.get("delivery_checkpoint"):
        return bundle
    raise PaymentTransactionWorkerError(
        f"Transaksi tidak dapat di-claim untuk approval. Status saat ini: {tx.status or '-'}"
    )


def _reload_staging_approval_for_delivery(
    db: Session,
    *,
    action_id: int,
) -> tuple[TelegramAction, TransactionBundle]:
    db.expire_all()
    action = db.scalar(
        select(TelegramAction)
        .where(TelegramAction.id == action_id)
        .with_for_update()
    )
    if action is None:
        raise PaymentTransactionWorkerError(
            "Approval action hilang sebelum staging delivery."
        )
    bundle = load_transaction_bundle(
        db,
        transaction_id=_transaction_id(action),
        for_update=True,
        lock_related=True,
    )
    validate_approval_snapshot(bundle, action)
    _validate_staging_target(bundle, action)
    return action, bundle


def _release_staging_approval_before_delivery(
    db: Session,
    *,
    action: TelegramAction,
) -> None:
    payload = dict(action.payload or {})
    if payload.get("delivery_started_at") or payload.get("delivery_checkpoint"):
        raise PaymentTransactionWorkerError(
            "Staging approval tidak dapat dilepas setelah delivery dimulai."
        )
    action.status = "planned"
    action.last_error = None
    action.result = None
    action.processed_at = None
    action.locked_by = None
    action.locked_at = None
    action.next_attempt_at = None
    db.flush()


def _approval_access_message(access_rows: list[tuple[str, str]]) -> str:
    text = (
        f"{ANNOUNCEMENT_ICON} <b>PANDUAN AKSES GRUP VIP</b> {ANNOUNCEMENT_ICON}\n"
        "Mohon baca dulu sebelum masuk grup\n\n"
        f"{WARNING_ICON} <i>JANGAN MASUK LEWAT LINK KALO SUDAH KLIK LINK VIP</i> {WARNING_ICON}\n"
        f"{WARNING_ICON} <i>SILAHKAN TERUSKAN PESAN LINK INI KE CATATAN PRIBADI</i> {WARNING_ICON}\n"
        f"{WARNING_ICON} <i>CARI NAMA VIP NYA, TERUS PIN GRUP VIPNYA</i> {WARNING_ICON}\n\n"
        "🔗 <b>LINK VIP ANDA :</b>\n\n"
    )
    for name, link in access_rows:
        text += f"NAMA VIP : {html.escape(name)}\nLINK : {html.escape(link)}\n\n"
    text += (
        f"{WARNING_ICON} <b>LINK INI ADALAH LINK AKSES PRIBADI ANDA</b>\n"
        "JIKA MEMERLUKAN REJOIN, BOT AKAN MENGGUNAKAN LINK YANG SAMA "
        f"SELAMA HAK AKSES MASIH AKTIF {WARNING_ICON}"
    )
    return text


def _prepare_approval_access(
    db: Session,
    *,
    client: TelegramApiClient,
    bundle: TransactionBundle,
    action: TelegramAction,
) -> tuple[str, list[dict[str, Any]]]:
    tx = bundle.transaction
    target_user_id = int(tx.user_id)
    package_map = {int(package.id): package for package in bundle.packages}
    access_rows: list[tuple[str, str]] = []
    access_meta: list[dict[str, Any]] = []

    for item in bundle.items:
        package = package_map[int(item.package_id)]
        name = (package.nama or item.package_name_snapshot or f"Package {package.id}").strip()
        static_link = (package.link or "").strip()
        if static_link:
            access_rows.append((name, static_link))
            access_meta.append(
                {"package_id": int(package.id), "mode": "static", "reused": True}
            )
            continue
        if package.group_id is None or int(package.group_id) == 0:
            raise PaymentTransactionWorkerError(
                f"Package ID {package.id} tidak punya link atau group_id."
            )
        provisioned = provision_personal_invite(
            db,
            client=client,
            user_id=target_user_id,
            package=package,
            created_by=action.created_by,
        )
        access_rows.append((name, provisioned.record.invite_link))
        access_meta.append(
            {
                "package_id": int(package.id),
                "mode": "personal_invite",
                "reused": provisioned.reused,
                "telegram_created": provisioned.telegram_created,
                "personal_invite_link_id": int(provisioned.record.id),
            }
        )

    return _approval_access_message(access_rows), access_meta


def _mark_delivery_started(db: Session, *, action_id: int) -> None:
    action = db.get(TelegramAction, action_id)
    if action is None:
        raise PaymentTransactionWorkerError("Telegram action hilang sebelum delivery.")
    payload = dict(action.payload or {})
    if payload.get("delivery_checkpoint"):
        return
    if payload.get("delivery_started_at"):
        raise PaymentTransactionAmbiguousDeliveryError(
            "Delivery pernah dimulai tanpa checkpoint; auto-resend diblokir."
        )
    _set_action_payload_fields(
        db,
        action_id,
        delivery_started_at=datetime.now(timezone.utc).isoformat(),
    )
    db.commit()


def _record_delivery_checkpoint(
    db: Session,
    *,
    action_id: int,
    telegram_message: dict[str, Any],
    access_meta: list[dict[str, Any]] | None = None,
) -> None:
    checkpoint = {
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "message_id": telegram_message.get("message_id"),
        "chat_id": (telegram_message.get("chat") or {}).get("id"),
    }
    _set_action_payload_fields(
        db,
        action_id,
        delivery_checkpoint=checkpoint,
        access_provisioning=access_meta or [],
    )
    db.commit()


def _complete_action_inline(
    action: TelegramAction,
    *,
    worker_name: str,
    result: dict[str, Any],
) -> None:
    now = datetime.now(timezone.utc)
    final_result = dict(result)
    final_result["worker"] = worker_name
    final_result["completed_at"] = now.isoformat()
    action.status = "completed"
    action.last_error = None
    action.result = final_result
    action.processed_at = now
    action.locked_by = None
    action.locked_at = None
    action.next_attempt_at = None


def finalize_approval(
    db: Session,
    *,
    action_id: int,
    worker_name: str,
) -> dict[str, Any]:
    action = db.scalar(
        select(TelegramAction).where(TelegramAction.id == action_id).with_for_update()
    )
    if action is None or action.status != "processing":
        raise PaymentTransactionWorkerError("Approval action bukan processing.")
    payload = dict(action.payload or {})
    if not payload.get("delivery_checkpoint"):
        raise PaymentTransactionWorkerError("Approval belum punya delivery checkpoint.")

    bundle = load_transaction_bundle(db, transaction_id=_transaction_id(action), for_update=True)
    tx = bundle.transaction
    validate_approval_snapshot(bundle, action)
    if tx.status != "processing":
        raise PaymentTransactionWorkerError(
            f"Approval finalizer membutuhkan status processing, saat ini: {tx.status or '-'}"
        )

    tx.status = "approved"
    db.flush()
    promo_consumed = consume_transaction_promo(db, transaction=tx)
    entitlements = grant_transaction_entitlements(
        db,
        transaction=tx,
        items=bundle.items,
        packages=bundle.packages,
    )
    completed_claim = complete_manual_claim_for_transaction(
        db,
        transaction_code=tx.transaction_code,
    )

    db.add(
        AuditLog(
            admin_user_id=action.created_by,
            action="payment.transaction.approve.finalize",
            resource_type="payment_transaction",
            resource_id=str(tx.id),
            description="Transaction approved via web transaction worker.",
            details={
                "transaction_code": tx.transaction_code,
                "telegram_action_id": action.id,
                "entitlement_count": len(entitlements),
                "promo_consumed": promo_consumed,
                "manual_claim_code": (
                    completed_claim.claim_code
                    if completed_claim is not None
                    else None
                ),
            },
        )
    )
    result = {
        "success": True,
        "decision": "approve",
        "transaction_id": tx.id,
        "transaction_code": tx.transaction_code,
        "transaction_status": "approved",
        "telegram_api_called": True,
        "delivery_checkpoint": payload.get("delivery_checkpoint"),
        "entitlement_count": len(entitlements),
        "promo_consumed": promo_consumed,
    }
    _complete_action_inline(action, worker_name=worker_name, result=result)
    db.commit()
    return result


def execute_approval_action(
    db: Session,
    *,
    action_id: int,
    worker_name: str,
    client: TelegramApiClient,
    expected_environment: Literal["production", "staging"] = "production",
) -> dict[str, Any]:
    action = db.get(TelegramAction, action_id)
    if action is None:
        raise PaymentTransactionWorkerError("Approval action tidak ditemukan.")
    validate_transaction_action(action, expected_environment=expected_environment)

    payload = dict(action.payload or {})
    if payload.get("delivery_started_at") and not payload.get("delivery_checkpoint"):
        raise PaymentTransactionAmbiguousDeliveryError(
            "Delivery approval ambiguous; verifikasi Telegram sebelum recovery manual."
        )

    if not payload.get("delivery_checkpoint"):
        bundle = _claim_transaction_processing(
            db,
            action,
            expected_environment=expected_environment,
        )
        if expected_environment == "staging":
            _validate_staging_target(
                load_transaction_bundle(
                    db,
                    transaction_id=_transaction_id(action),
                    for_update=True,
                ),
                action,
            )
        db.commit()
        try:
            if expected_environment == "staging":
                action, bundle = _reload_staging_approval_for_delivery(
                    db,
                    action_id=action_id,
                )
            message_text, access_meta = _prepare_approval_access(
                db,
                client=client,
                bundle=bundle,
                action=action,
            )
            target_user_id = int(bundle.transaction.user_id)
            _mark_delivery_started(db, action_id=action_id)
            try:
                telegram_message = client.send_message(
                    chat_id=target_user_id,
                    text=message_text,
                )
                _record_delivery_checkpoint(
                    db,
                    action_id=action_id,
                    telegram_message=telegram_message,
                    access_meta=access_meta,
                )
            except Exception as exc:
                raise PaymentTransactionAmbiguousDeliveryError(
                    "Approval delivery dimulai tetapi checkpoint belum terjamin; "
                    "auto-resend diblokir sampai verifikasi manual."
                ) from exc
        except PaymentTransactionAmbiguousDeliveryError:
            raise
        except Exception:
            db.rollback()
            # If delivery was not started, return transaction to pending so owner
            # can retry safely. Once delivery_started_at exists, do not auto-reset.
            recovery_action = db.scalar(
                select(TelegramAction)
                .where(TelegramAction.id == action_id)
                .with_for_update()
            )
            recovery_payload = dict(recovery_action.payload or {}) if recovery_action else {}
            if not recovery_payload.get("delivery_started_at"):
                recovery_bundle = load_transaction_bundle(
                    db,
                    transaction_id=_transaction_id(recovery_action or action),
                    for_update=True,
                )
                recovery_changed = False
                if recovery_bundle.transaction.status == "processing":
                    recovery_bundle.transaction.status = "pending"
                    recovery_changed = True
                if expected_environment == "staging" and recovery_action is not None:
                    _release_staging_approval_before_delivery(
                        db,
                        action=recovery_action,
                    )
                    recovery_changed = True
                if recovery_changed:
                    db.commit()
            raise

    return finalize_approval(db, action_id=action_id, worker_name=worker_name)


def _rejection_message(reason: str | None) -> str:
    reason_text = (reason or "Bukti transfer tidak jelas atau tidak valid").strip()
    return (
        "❌ <b>Pembayaran kamu ditolak oleh admin.</b>\n\n"
        f"Alasan: <b>{html.escape(reason_text)}</b>\n\n"
        "Silakan hubungi admin jika merasa ada kesalahan."
    )


def _finalize_rejection_decision(db: Session, *, action: TelegramAction) -> PaymentTransaction:
    bundle = load_transaction_bundle(
        db,
        transaction_id=_transaction_id(action),
        for_update=True,
        require_items=False,
    )
    tx = bundle.transaction
    payload = dict(action.payload or {})

    if payload.get("decision_finalized") is True:
        if tx.status != "rejected":
            raise PaymentTransactionWorkerError("Checkpoint reject ada tetapi status transaksi bukan rejected.")
        return tx

    if tx.status != "pending":
        raise PaymentTransactionWorkerError(
            f"Transaksi tidak dapat ditolak. Status saat ini: {tx.status or '-'}"
        )
    tx.status = "rejected"
    promo_released = release_transaction_promo(db, transaction=tx)
    db.add(
        AuditLog(
            admin_user_id=action.created_by,
            action="payment.transaction.reject.finalize",
            resource_type="payment_transaction",
            resource_id=str(tx.id),
            description="Transaction rejected via web transaction worker.",
            details={
                "transaction_code": tx.transaction_code,
                "telegram_action_id": action.id,
                "reason": payload.get("reason"),
                "promo_released": promo_released,
            },
        )
    )
    payload["decision_finalized"] = True
    payload["promo_released"] = promo_released
    action.payload = payload
    db.commit()
    return tx


def execute_rejection_action(
    db: Session,
    *,
    action_id: int,
    worker_name: str,
    client: TelegramApiClient,
    expected_environment: Literal["production", "staging"] = "production",
) -> dict[str, Any]:
    action = db.get(TelegramAction, action_id)
    if action is None:
        raise PaymentTransactionWorkerError("Rejection action tidak ditemukan.")
    validate_transaction_action(action, expected_environment=expected_environment)
    payload = dict(action.payload or {})

    if expected_environment == "staging":
        _validate_staging_target(
            load_transaction_bundle(
                db,
                transaction_id=_transaction_id(action),
                for_update=True,
            ),
            action,
        )
    tx = _finalize_rejection_decision(db, action=action)
    action = db.get(TelegramAction, action_id)
    payload = dict(action.payload or {})
    if payload.get("delivery_started_at") and not payload.get("delivery_checkpoint"):
        raise PaymentTransactionAmbiguousDeliveryError(
            "Delivery rejection ambiguous; verifikasi Telegram sebelum recovery manual."
        )

    if not payload.get("delivery_checkpoint"):
        target_user_id = int(tx.user_id)
        _mark_delivery_started(db, action_id=action_id)
        try:
            telegram_message = client.send_message(
                chat_id=target_user_id,
                text=_rejection_message(payload.get("reason")),
            )
            _record_delivery_checkpoint(
                db,
                action_id=action_id,
                telegram_message=telegram_message,
            )
        except Exception as exc:
            raise PaymentTransactionAmbiguousDeliveryError(
                "Rejection delivery dimulai tetapi checkpoint belum terjamin; "
                "auto-resend diblokir sampai verifikasi manual."
            ) from exc

    action = db.scalar(
        select(TelegramAction).where(TelegramAction.id == action_id).with_for_update()
    )
    if action is None or action.status != "processing":
        raise PaymentTransactionWorkerError("Rejection action bukan processing saat complete.")
    payload = dict(action.payload or {})
    result = {
        "success": True,
        "decision": "reject",
        "transaction_id": tx.id,
        "transaction_code": tx.transaction_code,
        "transaction_status": "rejected",
        "telegram_api_called": True,
        "delivery_checkpoint": payload.get("delivery_checkpoint"),
        "promo_released": bool(payload.get("promo_released", False)),
    }
    _complete_action_inline(action, worker_name=worker_name, result=result)
    db.commit()
    return result


def execute_transaction_decision_action(
    db: Session,
    *,
    action_id: int,
    worker_name: str,
    client: TelegramApiClient,
    expected_environment: Literal["production", "staging"] = "production",
) -> dict[str, Any]:
    action = db.get(TelegramAction, action_id)
    if action is None:
        raise PaymentTransactionWorkerError("Telegram action tidak ditemukan.")
    decision = validate_transaction_action(
        action, expected_environment=expected_environment
    )
    if decision == "approve":
        return execute_approval_action(
            db,
            action_id=action_id,
            worker_name=worker_name,
            client=client,
            expected_environment=expected_environment,
        )
    return execute_rejection_action(
        db,
        action_id=action_id,
        worker_name=worker_name,
        client=client,
        expected_environment=expected_environment,
    )


def production_transaction_worker_is_enabled() -> bool:
    return (
        settings.app_env == "production"
        and settings.telegram_live_execution is True
        and settings.telegram_transaction_execution_enabled is True
    )


def verify_production_transaction_worker_runtime() -> None:
    database_name = engine.url.database
    if not engine.url.drivername.startswith("postgresql"):
        raise PaymentTransactionWorkerSafetyError("Target transaction worker bukan PostgreSQL.")
    if settings.app_env != "production":
        raise PaymentTransactionWorkerSafetyError("APP_ENV harus production.")
    expected_database = settings.payment_import_production_database.strip()
    if not expected_database:
        raise PaymentTransactionWorkerSafetyError("Database production belum dikonfigurasi.")
    if database_name != expected_database:
        raise PaymentTransactionWorkerSafetyError(
            "Transaction worker tidak terhubung ke exact production database."
        )
    if settings.telegram_live_execution is not True:
        raise PaymentTransactionWorkerSafetyError("TELEGRAM_LIVE_EXECUTION harus true.")
    if settings.telegram_transaction_execution_enabled is not True:
        raise PaymentTransactionWorkerSafetyError(
            "TELEGRAM_TRANSACTION_EXECUTION_ENABLED harus true."
        )
    if settings.telegram_payment_bot_token is None:
        raise PaymentTransactionWorkerSafetyError("Telegram payment bot token belum tersedia.")
    if settings.telegram_payment_expected_bot_id <= 0:
        raise PaymentTransactionWorkerSafetyError(
            "TELEGRAM_PAYMENT_EXPECTED_BOT_ID belum valid."
        )


def verify_staging_transaction_worker_runtime() -> None:
    database_name = engine.url.database
    if not engine.url.drivername.startswith("postgresql"):
        raise PaymentTransactionWorkerSafetyError("Target staging worker bukan PostgreSQL.")
    if settings.app_env != "staging":
        raise PaymentTransactionWorkerSafetyError("APP_ENV harus staging.")
    # Controlled transaction staging identity only: the payment-import
    # settings describe a different domain and must not arm this worker.
    expected = configured_staging_identity(settings)
    if (
        not expected.database
        or not expected.host
        or not expected.user
        or expected.port <= 0
    ):
        raise PaymentTransactionWorkerSafetyError(
            "Exact staging database identity belum dikonfigurasi."
        )
    if (
        database_name != expected.database
        or engine.url.host != expected.host
        or engine.url.port != expected.port
        or engine.url.username != expected.user
    ):
        raise PaymentTransactionWorkerSafetyError(
            "Transaction worker tidak terhubung ke exact staging database identity."
        )
    if settings.telegram_live_execution is not True:
        raise PaymentTransactionWorkerSafetyError("TELEGRAM_LIVE_EXECUTION harus true untuk opt-in staging.")
    if settings.telegram_transaction_staging_execution_enabled is not True:
        raise PaymentTransactionWorkerSafetyError(
            "TELEGRAM_TRANSACTION_STAGING_EXECUTION_ENABLED harus true."
        )
    if (
        settings.telegram_payment_bot_token is None
        or not settings.telegram_payment_bot_token.get_secret_value().strip()
    ):
        raise PaymentTransactionWorkerSafetyError("Telegram staging payment bot token belum tersedia.")
    if settings.telegram_transaction_staging_expected_bot_id <= 0:
        raise PaymentTransactionWorkerSafetyError(
            "TELEGRAM_TRANSACTION_STAGING_EXPECTED_BOT_ID belum valid."
        )
