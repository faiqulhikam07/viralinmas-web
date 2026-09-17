"""Monitor Bot V1 command service (MON-002..MON-009).

Thin Telegram command layer over existing domain services. READ-ONLY +
ACKNOWLEDGE only — no shell, no retry, no destructive commands.
All replies are credential-free by construction; exceptions are mapped
to safe messages carrying only the error class name.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.operations import (
    AlertSeverity,
    AlertStatus,
    IncidentStatus,
    MonitorAlertDelivery,
    MonitorDeliveryStatus,
    OperationalAlert,
    OperationalIncident,
)
from app.services import backup_service as backup_svc
from app.services import bot_registry_service as bots_svc
from app.services import operational_monitoring_service as oms
from app.services import operations_service as ops_svc
from app.services.monitor_bot_config import (
    MonitorBotConfig,
    MonitorBotOperator,
    operator_for_telegram_id,
    resolve_admin_user,
)
from app.services.monitor_bot_transport import (
    MonitorSendOutcome,
    MonitorSendResult,
    MonitorTransport,
    fit_telegram_text,
)


# ==========================================
# UPDATE / COMMAND PARSING
# ==========================================

ALLOWED_COMMANDS = frozenset({
    "start", "help", "status", "bots", "alerts", "queues",
    "backups", "incidents", "ack",
})

DESTRUCTIVE_COMMANDS = frozenset({
    "resolve", "delete", "retry", "restart", "deploy", "exec",
    "shell", "sql", "drop", "reset", "stop", "start_service",
})

DENIED_MESSAGE = "Akses ditolak. Telegram ID tidak terdaftar sebagai operator."

HELP_TEXT = (
    "Monitor Bot VIRALINMAS (internal OWNER/ADMIN).\n"
    "Read-only + acknowledge.\n\n"
    "/status — ringkasan kesehatan\n"
    "/bots — status fleet bot\n"
    "/alerts — alert aktif (CRITICAL dulu)\n"
    "/queues — kesehatan queue\n"
    "/backups — status backup terakhir\n"
    "/incidents — incident terbuka\n"
    "/ack alert <id> — acknowledge alert\n"
    "/ack incident <nomor> — acknowledge incident"
)


def extract_message(update: dict[str, Any]) -> tuple[int | None, int | None, str | None]:
    """Return (telegram_user_id, chat_id, text) or Nones for malformed updates."""
    if not isinstance(update, dict):
        return None, None, None
    message = update.get("message")
    if not isinstance(message, dict):
        return None, None, None
    sender = message.get("from")
    chat = message.get("chat")
    text = message.get("text")
    telegram_user_id = sender.get("id") if isinstance(sender, dict) else None
    chat_id = chat.get("id") if isinstance(chat, dict) else None
    if not isinstance(telegram_user_id, int) or not isinstance(chat_id, int):
        return None, None, None
    if not isinstance(text, str) or not text.strip():
        return telegram_user_id, chat_id, None
    return telegram_user_id, chat_id, text.strip()


def parse_command(text: str) -> tuple[str, list[str]]:
    """Parse '/cmd args...' — strips optional @botname suffix, lowercases cmd."""
    first, _, rest = text.partition(" ")
    cmd = first.strip()
    if cmd.startswith("/"):
        cmd = cmd[1:]
    cmd = cmd.split("@", 1)[0].strip().lower()
    args = rest.strip().split() if rest.strip() else []
    return cmd, args


# ==========================================
# ENTRYPOINT
# ==========================================

def handle_update(
    db: Session,
    config: MonitorBotConfig,
    update: dict[str, Any],
) -> tuple[int | None, str | None]:
    """Handle one Telegram update. Returns (chat_id, reply) or (None, None).

    Malformed updates yield no reply. Unknown operators get a denial
    reply but never any data.
    """
    telegram_user_id, chat_id, text = extract_message(update)
    if chat_id is None:
        return None, None
    operator = operator_for_telegram_id(config, telegram_user_id)
    if operator is None:
        return chat_id, DENIED_MESSAGE
    # Fail closed for stale mappings too: a telegram ID whose configured
    # username has no active OWNER/ADMIN row gets no data and no ack.
    # Ack paths re-resolve via _require_admin (defense in depth + actor).
    if resolve_admin_user(db, operator) is None:
        return chat_id, DENIED_MESSAGE
    if text is None:
        return chat_id, "Perintah tidak dikenali. Kirim /help."
    command, args = parse_command(text)
    if command in DESTRUCTIVE_COMMANDS:
        return chat_id, "Perintah tidak tersedia di Monitor Bot V1 (read-only + acknowledge)."
    if command not in ALLOWED_COMMANDS:
        return chat_id, "Perintah tidak dikenali. Kirim /help."
    try:
        reply = _dispatch(db, config, operator, command, args)
    except HTTPException as exc:
        reply = _safe_detail(exc.detail)
    except Exception as exc:  # noqa: BLE001
        reply = f"Gagal memproses perintah ({exc.__class__.__name__})."
    return chat_id, reply


def _safe_detail(detail: Any) -> str:
    if isinstance(detail, str) and detail.strip():
        return detail.strip()[:500]
    return "Permintaan tidak dapat diproses."


def _dispatch(
    db: Session,
    config: MonitorBotConfig,
    operator: MonitorBotOperator,
    command: str,
    args: list[str],
) -> str:
    if command in {"start", "help"}:
        return HELP_TEXT
    if command == "status":
        return _cmd_status(db)
    if command == "bots":
        return _cmd_bots(db)
    if command == "alerts":
        return _cmd_alerts(db, config.page_size)
    if command == "queues":
        return _cmd_queues(db)
    if command == "backups":
        return _cmd_backups(db)
    if command == "incidents":
        return _cmd_incidents(db, config.page_size)
    if command == "ack":
        return _cmd_ack(db, operator, args)
    return "Perintah tidak dikenali. Kirim /help."


def _require_admin(db: Session, operator: MonitorBotOperator):
    admin = resolve_admin_user(db, operator)
    if admin is None:
        raise HTTPException(status_code=403, detail=DENIED_MESSAGE)
    return admin


# ==========================================
# READ COMMANDS
# ==========================================

def _cmd_status(db: Session) -> str:
    summary = ops_svc.get_health_summary(db)
    queues = oms.collect_queue_metrics(db)
    records, _ = backup_svc.list_backups(db, limit=1)
    release = oms.collect_release_health(db)
    lines = [
        f"STATUS: {summary.overall_status.upper()}",
        f"Komponen: {summary.healthy_count} sehat / "
        f"{summary.degraded_count} degraded / "
        f"{summary.unhealthy_count} gangguan / "
        f"{summary.unknown_count} unknown",
        f"Alert aktif: {summary.active_alerts_count} | "
        f"Incident terbuka: {summary.open_incidents_count}",
    ]
    queue_bits = ", ".join(f"{m.queue_key}={m.classification}" for m in queues)
    lines.append(f"Queue: {queue_bits or 'n/a'}")
    if records:
        latest = records[0]
        lines.append(
            f"Backup: {latest.backup_key} [{latest.status.value}] "
            f"verified={'ya' if latest.verified_at else 'belum'} "
            f"restore_test={'ya' if latest.restore_tested_at else 'belum'}"
        )
    else:
        lines.append("Backup: belum ada")
    lines.append(f"Release: {release.status}")
    return "\n".join(lines)


def _cmd_bots(db: Session) -> str:
    bots = bots_svc.list_bots(db)
    summary = bots_svc.monitoring_summary(db)
    lines = [
        f"BOTS: {summary.online} online / {summary.offline} offline / "
        f"{summary.degraded} degraded / {summary.unknown} unknown "
        f"(total {summary.total})"
    ]
    for bot in bots[:20]:
        eff = bots_svc.effective_bot_status(bot)
        lines.append(f"- {bot.bot_key}: {eff.value}")
    if len(bots) > 20:
        lines.append(f"... dan {len(bots) - 20} lainnya")
    return "\n".join(lines)


_SEVERITY_RANK = {"CRITICAL": 0, "WARNING": 1, "INFO": 2}


def _cmd_alerts(db: Session, page_size: int) -> str:
    alerts, total = ops_svc.list_alerts(db, limit=page_size)
    if not alerts:
        return "ALERTS: tidak ada alert (total 0)."
    ordered = sorted(alerts, key=lambda a: _SEVERITY_RANK.get(a.severity.value, 9))
    lines = [f"ALERTS (menampilkan {len(ordered)} dari {total}):"]
    for alert in ordered:
        lines.append(
            f"#{alert.id} [{alert.severity.value}] {alert.status.value}: "
            f"{alert.title[:80]}"
        )
    return "\n".join(lines)


def _cmd_queues(db: Session) -> str:
    metrics = oms.collect_queue_metrics(db)
    lines = ["QUEUES (read-only, tanpa retry):"]
    for m in metrics:
        lines.append(
            f"- {m.queue_key}: {m.classification} "
            f"(pending={m.pending} processing={m.processing} "
            f"stale={m.stale_processing} failed={m.failed} "
            f"retryable={m.retryable} ambiguous={m.ambiguous})"
        )
    return "\n".join(lines)


def _cmd_backups(db: Session) -> str:
    records, total = backup_svc.list_backups(db, limit=3)
    if not records:
        return "BACKUPS: belum ada backup (total 0)."
    lines = [f"BACKUPS (menampilkan {len(records)} dari {total}):"]
    for record in records:
        lines.append(
            f"- {record.backup_key} [{record.status.value}] "
            f"offserver={record.offserver_status.value} "
            f"verified={'ya' if record.verified_at else 'belum'} "
            f"restore_test={'ya' if record.restore_tested_at else 'belum'}"
        )
    return "\n".join(lines)


def _cmd_incidents(db: Session, page_size: int) -> str:
    incidents, total = ops_svc.list_incidents(db, limit=page_size)
    if not incidents:
        return "INCIDENTS: tidak ada incident (total 0)."
    lines = [f"INCIDENTS (menampilkan {len(incidents)} dari {total}):"]
    for incident in incidents:
        opened = incident.opened_at.isoformat(timespec="minutes") if incident.opened_at else "n/a"
        lines.append(
            f"- {incident.incident_number} [{incident.severity.value}] "
            f"{incident.status.value}: {incident.title[:80]} ({opened})"
        )
    return "\n".join(lines)


# ==========================================
# ACKNOWLEDGE (MON-009)
# ==========================================

def _cmd_ack(db: Session, operator: MonitorBotOperator, args: list[str]) -> str:
    if len(args) < 2:
        return "Format: /ack alert <id>  atau  /ack incident <nomor>"
    kind = args[0].strip().lower()
    target = args[1].strip()
    if kind == "alert":
        return _ack_alert(db, operator, target)
    if kind == "incident":
        return _ack_incident(db, operator, target)
    return "Format: /ack alert <id>  atau  /ack incident <nomor>"


def _ack_alert(db: Session, operator: MonitorBotOperator, target: str) -> str:
    try:
        alert_id = int(target)
    except ValueError:
        return "ID alert harus angka. Contoh: /ack alert 12"
    if alert_id <= 0:
        return "ID alert harus angka positif."
    admin = _require_admin(db, operator)
    alert = ops_svc.acknowledge_alert(db, alert_id, admin)
    return f"Alert #{alert.id} di-acknowledge oleh {admin.username}."


def _ack_incident(db: Session, operator: MonitorBotOperator, target: str) -> str:
    incident = db.scalar(
        select(OperationalIncident).where(
            OperationalIncident.incident_number == target.strip().upper()
        )
    )
    if incident is None:
        return "Incident tidak ditemukan."
    admin = _require_admin(db, operator)
    updated = ops_svc.acknowledge_incident(db, incident.id, admin)
    return f"Incident {updated.incident_number} di-acknowledge oleh {admin.username}."


# ==========================================
# NOTIFICATION (MON-008)
# ==========================================

FAILED_RETRY_DELAY = timedelta(minutes=5)
AMBIGUOUS_RETRY_DELAY = timedelta(minutes=15)


def _as_aware_utc(dt: datetime | None) -> datetime | None:
    """Normalize DB datetimes to aware UTC (SQLite returns naive)."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _get_or_create_delivery(
    db: Session, *, alert_id: int, chat_id: int
) -> MonitorAlertDelivery:
    row = db.scalar(
        select(MonitorAlertDelivery).where(
            MonitorAlertDelivery.alert_id == alert_id,
            MonitorAlertDelivery.chat_id == chat_id,
        )
    )
    if row is not None:
        return row
    row = MonitorAlertDelivery(
        alert_id=alert_id,
        chat_id=chat_id,
        status=MonitorDeliveryStatus.FAILED,
        attempt_count=0,
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        row = db.scalar(
            select(MonitorAlertDelivery).where(
                MonitorAlertDelivery.alert_id == alert_id,
                MonitorAlertDelivery.chat_id == chat_id,
            )
        )
        if row is None:
            raise
        return row
    db.refresh(row)
    return row


def _notification_text(alert: OperationalAlert) -> str:
    return (
        f"[{alert.severity.value}] {alert.title[:120]}\n"
        f"id=#{alert.id} sumber={alert.source} "
        f"muncul={alert.occurrence_count}x"
    )


def scan_and_notify(
    db: Session,
    config: MonitorBotConfig,
    transport: MonitorTransport,
) -> dict[str, int]:
    """Send new WARNING/CRITICAL active alerts to operator chats.

    Dedupe is durable: SENT rows are never re-sent (restart-safe).
    Resolved/recovered alerts produce no message (no flood).
    Ambiguous sends back off instead of blind-resending.
    """
    stats = {"sent": 0, "failed": 0, "ambiguous": 0, "skipped": 0}
    if not config.notify_enabled:
        return stats
    now = datetime.now(timezone.utc)
    chat_ids = [op.telegram_user_id for op in config.operators]
    for chat_id in chat_ids:
        alerts, _ = ops_svc.list_alerts(
            db, status=AlertStatus.ACTIVE, limit=100
        )
        for alert in alerts:
            if alert.severity.value not in config.notify_severities:
                stats["skipped"] += 1
                continue
            delivery = _get_or_create_delivery(
                db, alert_id=alert.id, chat_id=chat_id
            )
            if delivery.status == MonitorDeliveryStatus.SENT:
                stats["skipped"] += 1
                continue
            if _as_aware_utc(delivery.next_retry_at) is not None and _as_aware_utc(delivery.next_retry_at) > now:
                stats["skipped"] += 1
                continue
            try:
                result = transport.send_message(
                    chat_id=chat_id,
                    text=fit_telegram_text(_notification_text(alert)),
                )
            except Exception as exc:  # noqa: BLE001
                result = MonitorSendResult(
                    outcome=MonitorSendOutcome.AMBIGUOUS,
                    error_class=exc.__class__.__name__[:100],
                )
            delivery.attempt_count += 1
            if result.outcome == MonitorSendOutcome.SENT:
                delivery.status = MonitorDeliveryStatus.SENT
                delivery.sent_at = now
                delivery.next_retry_at = None
                delivery.last_error = None
                stats["sent"] += 1
            elif result.outcome == MonitorSendOutcome.AMBIGUOUS:
                delivery.status = MonitorDeliveryStatus.AMBIGUOUS
                delivery.next_retry_at = now + AMBIGUOUS_RETRY_DELAY
                delivery.last_error = (result.error_class or "Unknown")[:100]
                stats["ambiguous"] += 1
            else:
                delivery.status = MonitorDeliveryStatus.FAILED
                delivery.next_retry_at = now + FAILED_RETRY_DELAY
                delivery.last_error = (result.error_class or "Unknown")[:100]
                stats["failed"] += 1
            db.commit()
    return stats
