from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    AdminUser,
    AuditLog,
    PaymentTransaction,
    TelegramAction,
    TransactionItem,
    VipPackage,
)
from app.services.telegram_action_service import (
    enqueue_telegram_action,
    get_telegram_action_by_idempotency_key,
)

Decision = Literal["approve", "reject"]

APPROVABLE_PACKAGE_TYPES = {"single", "take_several", "take_all"}
ACTIVE_DECISION_STATUSES = {"planned", "processing", "failed", "completed"}


def _csv_values(raw: str) -> set[str]:
    return {value.strip() for value in str(raw or "").split(",") if value.strip()}


def _staging_target_is_allowed(context: "TransactionDecisionContext") -> bool:
    allowed_users = _csv_values(settings.telegram_transaction_staging_user_ids)
    allowed_packages = _csv_values(settings.telegram_transaction_staging_package_ids)
    allowed_chats = _csv_values(settings.telegram_transaction_staging_chat_ids)
    allowed_links = _csv_values(settings.telegram_transaction_staging_static_links)
    tx = context.transaction
    if str(tx.user_id) not in allowed_users:
        return False
    if not allowed_packages or any(str(int(item.package_id)) not in allowed_packages for item in context.items):
        return False
    package_map = {int(package.id): package for package in context.packages}
    for item in context.items:
        package = package_map.get(int(item.package_id))
        if package is None:
            return False
        static_link = (package.link or "").strip()
        if static_link:
            if static_link not in allowed_links:
                return False
            continue
        if package.group_id is None or int(package.group_id) == 0:
            return False
        if str(int(package.group_id)) not in allowed_chats:
            return False
    return True


class PaymentTransactionDecisionNotFoundError(Exception):
    pass


class PaymentTransactionDecisionConflictError(Exception):
    def __init__(self, message: str, blockers: list[str] | None = None):
        super().__init__(message)
        self.blockers = blockers or []


@dataclass(frozen=True)
class TransactionDecisionContext:
    transaction: PaymentTransaction
    items: list[TransactionItem]
    packages: list[VipPackage]
    approve_action: TelegramAction | None
    reject_action: TelegramAction | None


def decision_idempotency_key(transaction_id: int, decision: Decision) -> str:
    return f"payment:transaction:{transaction_id}:{decision}:v1"


def load_context(db: Session, transaction_id: int, *, for_update: bool = False) -> TransactionDecisionContext:
    query = select(PaymentTransaction).where(PaymentTransaction.id == transaction_id)
    if for_update:
        query = query.with_for_update()
    transaction = db.scalar(query)
    if transaction is None:
        raise PaymentTransactionDecisionNotFoundError()

    items: list[TransactionItem] = []
    if transaction.transaction_code:
        items = list(
            db.scalars(
                select(TransactionItem)
                .where(TransactionItem.transaction_code == transaction.transaction_code)
                .order_by(TransactionItem.id.asc())
            ).all()
        )

    package_ids = sorted({int(item.package_id) for item in items})
    packages: list[VipPackage] = []
    if package_ids:
        packages = list(
            db.scalars(select(VipPackage).where(VipPackage.id.in_(package_ids))).all()
        )

    return TransactionDecisionContext(
        transaction=transaction,
        items=items,
        packages=packages,
        approve_action=get_telegram_action_by_idempotency_key(
            db, decision_idempotency_key(transaction_id, "approve")
        ),
        reject_action=get_telegram_action_by_idempotency_key(
            db, decision_idempotency_key(transaction_id, "reject")
        ),
    )


def _active_action(context: TransactionDecisionContext) -> tuple[TelegramAction | None, str | None]:
    for action, decision in (
        (context.approve_action, "approve"),
        (context.reject_action, "reject"),
    ):
        if action is not None and action.status in ACTIVE_DECISION_STATUSES:
            return action, decision
    return None, None


def build_readiness(context: TransactionDecisionContext) -> dict:
    tx = context.transaction
    common: list[str] = []
    if tx.status != "pending":
        common.append(f"Status transaksi harus pending, saat ini: {tx.status or '-'}.")
    if not tx.transaction_code or not tx.transaction_code.strip():
        common.append("Transaction code belum tersedia.")
    if tx.user_id is None or int(tx.user_id) <= 0:
        common.append("Telegram user_id transaksi belum valid.")

    active_action, active_decision = _active_action(context)
    if active_action is not None:
        common.append(
            f"Sudah ada action {active_decision} #{active_action.id} berstatus {active_action.status}."
        )

    approve_blockers = list(common)
    package_type = (tx.package_type or "").strip().lower()
    if package_type not in APPROVABLE_PACKAGE_TYPES:
        approve_blockers.append(
            "Web approval batch ini hanya mendukung package_type single/take_several/take_all."
        )
    if not context.items:
        approve_blockers.append(
            "transaction_items kosong; approval tidak boleh memakai fuzzy package mapping."
        )

    package_map = {int(pkg.id): pkg for pkg in context.packages}
    for item in context.items:
        pkg = package_map.get(int(item.package_id))
        if pkg is None:
            approve_blockers.append(f"Package ID {item.package_id} tidak ditemukan.")
            continue
        has_static_link = bool((pkg.link or "").strip())
        has_group = pkg.group_id is not None and int(pkg.group_id) != 0
        if not has_static_link and not has_group:
            approve_blockers.append(
                f"Package ID {pkg.id} belum punya static link atau group_id."
            )

    reject_blockers = list(common)
    return {
        "transaction_id": tx.id,
        "transaction_code": tx.transaction_code,
        "status": tx.status,
        "package_type": tx.package_type,
        "item_count": len(context.items),
        "package_ids": [int(item.package_id) for item in context.items],
        "can_approve": not approve_blockers,
        "can_reject": not reject_blockers,
        "approve_blockers": approve_blockers,
        "reject_blockers": reject_blockers,
        "active_action_id": active_action.id if active_action else None,
        "active_action_status": active_action.status if active_action else None,
        "active_action_decision": active_decision,
        "execution_mode": "worker_gated",
    }


def queue_transaction_decision(
    *,
    db: Session,
    owner: AdminUser,
    transaction_id: int,
    decision: Decision,
    reason: str | None = None,
) -> TelegramAction:
    context = load_context(db, transaction_id, for_update=True)
    readiness = build_readiness(context)
    blockers = (
        readiness["approve_blockers"]
        if decision == "approve"
        else readiness["reject_blockers"]
    )
    if blockers:
        raise PaymentTransactionDecisionConflictError(
            "Transaction decision belum siap: " + " ".join(blockers), blockers
        )

    tx = context.transaction
    assert tx.transaction_code is not None
    assert tx.user_id is not None

    is_staging = settings.app_env == "staging"
    staging_target_validated = False
    if is_staging:
        if settings.telegram_transaction_staging_execution_enabled is not True:
            raise PaymentTransactionDecisionConflictError(
                "Transaction staging memerlukan explicit staging execution opt-in."
            )
        if settings.telegram_live_execution is not True:
            raise PaymentTransactionDecisionConflictError(
                "Transaction staging memerlukan live execution gate."
            )
        staging_target_validated = _staging_target_is_allowed(context)
        if not staging_target_validated:
            raise PaymentTransactionDecisionConflictError(
                "Target transaction staging tidak cocok dengan allowlist user/package/chat/link."
            )

    action = enqueue_telegram_action(
        db,
        action_type=f"payment_transaction_{decision}",
        bot_key="payment",
        user_id=int(tx.user_id),
        idempotency_key=decision_idempotency_key(transaction_id, decision),
        payload={
            "contract_version": 2,
            "transaction_id": tx.id,
            "transaction_code": tx.transaction_code,
            "decision": decision,
            "reason": reason,
            "package_type": tx.package_type,
            "package_ids": [int(item.package_id) for item in context.items],
            "environment": settings.app_env,
            "execution_enabled": (
                (settings.app_env == "production"
                 and settings.telegram_live_execution is True
                 and settings.telegram_transaction_execution_enabled is True)
                or (
                    is_staging
                    and settings.telegram_live_execution is True
                    and settings.telegram_transaction_staging_execution_enabled is True
                    and staging_target_validated
                )
            ),
            "staging_target_validated": staging_target_validated,
            "worker_ready": True,
            "requested_via": "web",
        },
        created_by=owner.id,
    )

    db.add(
        AuditLog(
            admin_user_id=owner.id,
            action=f"payment.transaction.{decision}.queue",
            resource_type="payment_transaction",
            resource_id=str(tx.id),
            description=f"Transaction {decision} action diantrikan dari web.",
            details={
                "transaction_id": tx.id,
                "transaction_code": tx.transaction_code,
                "telegram_action_id": action.id,
                "worker_ready": True,
                "execution_enabled": bool(action.payload.get("execution_enabled", False)),
                "transaction_status_unchanged": tx.status,
            },
        )
    )
    db.commit()
    db.refresh(action)
    return action


def serialize_decision_action(action: TelegramAction) -> dict:
    payload = dict(action.payload or {})
    return {
        "action_id": int(action.id),
        "action_type": action.action_type,
        "action_status": action.status,
        "decision": payload.get("decision"),
        "transaction_id": int(payload["transaction_id"]),
        "transaction_code": str(payload["transaction_code"]),
        "user_id": int(action.user_id),
        "environment": str(payload.get("environment") or settings.app_env),
        "execution_enabled": bool(payload.get("execution_enabled", False)),
        "worker_ready": bool(payload.get("worker_ready", False)),
        "reason": payload.get("reason"),
    }
