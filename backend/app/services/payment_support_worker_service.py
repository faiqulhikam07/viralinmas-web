from datetime import datetime, timedelta, timezone
import html
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.models import AuditLog, PaymentSupportTicket, TelegramAction
from app.services.telegram_api_client import TelegramApiClient
from app.services.telegram_worker_service import (
    MAX_TELEGRAM_ACTION_ATTEMPTS,
    complete_processing_action,
    fail_processing_action,
)


SUPPORT_ACTION_TYPES = (
    "payment_support_reply",
    "payment_support_close",
)

DEFAULT_SUPPORT_STALE_SECONDS = 120


class PaymentSupportWorkerError(Exception):
    pass


class PaymentSupportWorkerSafetyError(PaymentSupportWorkerError):
    pass


class PaymentSupportDeliveryAmbiguousError(PaymentSupportWorkerError):
    pass


def verify_production_support_worker_runtime() -> None:
    if not engine.url.drivername.startswith("postgresql"):
        raise PaymentSupportWorkerSafetyError(
            "Target support worker bukan PostgreSQL."
        )
    if settings.app_env != "production":
        raise PaymentSupportWorkerSafetyError("APP_ENV harus production.")
    expected_database = settings.payment_import_production_database.strip()
    if not expected_database or engine.url.database != expected_database:
        raise PaymentSupportWorkerSafetyError(
            "Support worker tidak terhubung ke exact production database."
        )
    if settings.telegram_live_execution is not True:
        raise PaymentSupportWorkerSafetyError("TELEGRAM_LIVE_EXECUTION harus true.")
    if settings.telegram_support_execution_enabled is not True:
        raise PaymentSupportWorkerSafetyError(
            "TELEGRAM_SUPPORT_EXECUTION_ENABLED harus true."
        )
    if settings.telegram_payment_bot_token is None:
        raise PaymentSupportWorkerSafetyError(
            "Telegram payment bot token belum tersedia."
        )
    if settings.telegram_payment_expected_bot_id <= 0:
        raise PaymentSupportWorkerSafetyError(
            "TELEGRAM_PAYMENT_EXPECTED_BOT_ID belum valid."
        )


def recover_stale_support_actions(
    db: Session,
    *,
    worker_name: str,
    stale_after_seconds: int = DEFAULT_SUPPORT_STALE_SECONDS,
) -> list[TelegramAction]:
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=stale_after_seconds)
    actions = list(
        db.scalars(
            select(TelegramAction)
            .where(
                TelegramAction.status == "processing",
                TelegramAction.bot_key == "payment",
                TelegramAction.action_type.in_(SUPPORT_ACTION_TYPES),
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
                "Stale support delivery memiliki hasil ambigu; "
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
            action.last_error = "Stale support action mencapai retry limit."
            action.result = {
                "success": False,
                "ambiguous_delivery": False,
                "retry_limit_reached": True,
                "telegram_api_called": False,
            }
            action.processed_at = now
        else:
            action.status = "planned"
            action.last_error = "Recovered from stale support worker lock."
            action.result = None
            action.processed_at = None
        action.next_attempt_at = None
    db.flush()
    return actions


def claim_next_support_action(
    db: Session,
    *,
    worker_name: str,
) -> TelegramAction | None:
    now = datetime.now(timezone.utc)
    action = db.scalar(
        select(TelegramAction)
        .where(
            TelegramAction.status == "planned",
            TelegramAction.bot_key == "payment",
            TelegramAction.action_type.in_(SUPPORT_ACTION_TYPES),
            TelegramAction.attempt_count < MAX_TELEGRAM_ACTION_ATTEMPTS,
            or_(
                TelegramAction.next_attempt_at.is_(None),
                TelegramAction.next_attempt_at <= now,
            ),
            TelegramAction.payload.contains(
                {"worker_ready": True, "execution_enabled": True}
            ),
        )
        .order_by(TelegramAction.id.asc())
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    if action is None:
        return None
    action.status = "processing"
    action.attempt_count += 1
    action.last_error = None
    action.result = None
    action.processed_at = None
    action.locked_by = worker_name
    action.locked_at = now
    action.next_attempt_at = None
    action.payload = {
        **dict(action.payload or {}),
        "last_claimed_by": worker_name,
        "last_claimed_at": now.isoformat(),
    }
    db.flush()
    return action


def _load_action_and_ticket(
    db: Session,
    *,
    action_id: int,
    worker_name: str,
) -> tuple[TelegramAction, PaymentSupportTicket]:
    action = db.scalar(
        select(TelegramAction)
        .where(TelegramAction.id == action_id)
        .with_for_update()
    )
    if action is None:
        raise PaymentSupportWorkerError("Telegram action tidak ditemukan.")
    if action.action_type not in SUPPORT_ACTION_TYPES:
        raise PaymentSupportWorkerSafetyError("Action bukan support action.")
    if action.bot_key != "payment":
        raise PaymentSupportWorkerSafetyError("Support action bukan milik payment bot.")
    if action.status != "processing" or action.locked_by != worker_name:
        raise PaymentSupportWorkerSafetyError(
            "Support action tidak dimiliki worker aktif."
        )
    payload = dict(action.payload or {})
    try:
        ticket_id = int(payload["support_ticket_id"])
        target_user_id = int(payload["target_user_id"])
    except (KeyError, TypeError, ValueError) as exc:
        raise PaymentSupportWorkerSafetyError(
            "Support action identity tidak valid."
        ) from exc
    ticket = db.scalar(
        select(PaymentSupportTicket)
        .where(PaymentSupportTicket.id == ticket_id)
        .with_for_update()
    )
    if ticket is None:
        raise PaymentSupportWorkerSafetyError("Support ticket tidak ditemukan.")
    if (
        ticket.user_id != target_user_id
        or action.user_id != target_user_id
        or action.chat_id != target_user_id
    ):
        raise PaymentSupportWorkerSafetyError(
            "Support ticket dan Telegram target identity tidak cocok."
        )
    expected_operation = (
        "reply" if action.action_type == "payment_support_reply" else "close"
    )
    if payload.get("operation") != expected_operation:
        raise PaymentSupportWorkerSafetyError(
            "Support action operation tidak cocok."
        )
    if action.action_type == "payment_support_reply" and ticket.status == "closed":
        raise PaymentSupportWorkerSafetyError(
            "Reply diblokir karena support ticket sudah closed."
        )
    if action.action_type == "payment_support_close" and ticket.status != "closed":
        raise PaymentSupportWorkerSafetyError(
            "Close notification diblokir karena ticket tidak closed."
        )
    return action, ticket


def _require_execution_gates(action: TelegramAction) -> None:
    payload = dict(action.payload or {})
    if payload.get("environment") != settings.app_env:
        raise PaymentSupportWorkerSafetyError(
            "Support action bukan environment runtime yang aktif."
        )
    if settings.telegram_live_execution is not True:
        raise PaymentSupportWorkerSafetyError(
            "Telegram live execution diblokir oleh TELEGRAM_LIVE_EXECUTION=false."
        )
    if settings.telegram_support_execution_enabled is not True:
        raise PaymentSupportWorkerSafetyError(
            "Support delivery diblokir oleh TELEGRAM_SUPPORT_EXECUTION_ENABLED=false."
        )
    if payload.get("execution_enabled") is not True:
        raise PaymentSupportWorkerSafetyError(
            "Support action memiliki execution_enabled != true."
        )
    if payload.get("worker_ready") is not True:
        raise PaymentSupportWorkerSafetyError(
            "Support action memiliki worker_ready != true."
        )


def _message_for(action: TelegramAction) -> str:
    payload = dict(action.payload or {})
    if action.action_type == "payment_support_reply":
        reply_text = str(payload.get("reply_text") or "").strip()
        if not reply_text:
            raise PaymentSupportWorkerSafetyError("Isi balasan support kosong.")
        return "📩 <b>Balasan dari Admin:</b>\n\n" + html.escape(reply_text)
    return (
        "✅ <b>Tiket bantuan kamu sudah ditutup.</b>\n\n"
        "Jika masih ada kendala, silakan buka Bantuan Admin lagi."
    )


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
        },
    )
    db.commit()


def execute_support_action(
    db: Session,
    *,
    action_id: int,
    worker_name: str,
    client: TelegramApiClient,
) -> dict[str, Any]:
    try:
        action, ticket = _load_action_and_ticket(
            db, action_id=action_id, worker_name=worker_name
        )
        _require_execution_gates(action)
        message = _message_for(action)
        payload = dict(action.payload or {})
        checkpoint = payload.get("delivery_checkpoint")
        target_user_id = ticket.user_id
        action_type = action.action_type
        if checkpoint is None:
            payload["delivery_started_at"] = datetime.now(timezone.utc).isoformat()
            action.payload = payload
            db.commit()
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
            telegram_message = client.send_message(
                chat_id=target_user_id,
                text=message,
            )
            message_id = int(telegram_message["message_id"])
            telegram_chat = telegram_message.get("chat") or {}
            telegram_chat_id = int(telegram_chat.get("id", target_user_id))
        except Exception as exc:
            db.rollback()
            _fail_action(
                db,
                action_id=action_id,
                worker_name=worker_name,
                error=exc,
                ambiguous=True,
            )
            raise PaymentSupportDeliveryAmbiguousError(
                "Delivery support ambigu; retry otomatis diblokir."
            ) from exc

        try:
            action, _ = _load_action_and_ticket(
                db, action_id=action_id, worker_name=worker_name
            )
            payload = dict(action.payload or {})
            payload["delivery_checkpoint"] = {
                "recorded_at": datetime.now(timezone.utc).isoformat(),
                "message_id": message_id,
                "chat_id": telegram_chat_id,
            }
            action.payload = payload
            db.commit()
        except Exception as exc:
            db.rollback()
            _fail_action(
                db,
                action_id=action_id,
                worker_name=worker_name,
                error=exc,
                ambiguous=True,
            )
            raise PaymentSupportDeliveryAmbiguousError(
                "Delivery support berhasil tetapi checkpoint gagal disimpan."
            ) from exc

    try:
        action, ticket = _load_action_and_ticket(
            db, action_id=action_id, worker_name=worker_name
        )
        checkpoint = dict(action.payload or {}).get("delivery_checkpoint")
        if not isinstance(checkpoint, dict):
            raise PaymentSupportWorkerSafetyError(
                "Delivery checkpoint support tidak tersedia."
            )
        if action.action_type == "payment_support_reply":
            ticket.status = "replied"
            ticket.replied_at = datetime.now(timezone.utc)
            ticket.updated_at = datetime.now(timezone.utc)
        complete_processing_action(
            db,
            action_id=action.id,
            worker_name=worker_name,
            result={
                "success": True,
                "telegram_api_called": checkpoint is not None,
                "support_ticket_id": ticket.id,
                "ticket_status": ticket.status,
                "delivery_checkpoint": checkpoint,
            },
        )
        db.add(
            AuditLog(
                admin_user_id=action.created_by,
                action=(
                    "payment.support.reply.deliver"
                    if action.action_type == "payment_support_reply"
                    else "payment.support.close.notify"
                ),
                resource_type="payment_support_ticket",
                resource_id=str(ticket.id),
                description=f"Support delivery ticket #{ticket.id} selesai.",
                details={
                    "telegram_action_id": action.id,
                    "target_user_id": ticket.user_id,
                    "message_id": checkpoint.get("message_id"),
                },
            )
        )
        db.commit()
        return {
            "action_id": action.id,
            "action_type": action_type,
            "ticket_id": ticket.id,
            "ticket_status": ticket.status,
            "telegram_api_called": checkpoint is not None,
        }
    except Exception:
        db.rollback()
        raise
