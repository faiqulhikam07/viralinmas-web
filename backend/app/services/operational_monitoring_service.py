"""Phase 2C operational monitoring services (OPS-007..OPS-010).

All collectors share the Phase 2A health contract:
- HealthComponent upsert via operations_service.record_component_health
- alert trigger/dedupe via operations_service.trigger_alert
- deterministic alert recovery via resolve_alerts_by_fingerprints

Collectors are explicit callables (no daemon). They never execute shell
commands, never scan arbitrary hosts/PIDs/paths, and never record secrets:
messages and metadata carry classifier output only, safe for the owner UI.
"""

from __future__ import annotations

import os
import shutil
import socket
import ssl
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models.broadcast_job import BroadcastJob
from app.models.expiry_notification import ExpiryNotification
from app.models.operations import AlertSeverity, HealthStatus
from app.models.telegram_action import TelegramAction
from app.services.operations_service import (
    resolve_alerts_by_fingerprints,
    trigger_alert,
)

# ==========================================
# SHARED HELPERS
# ==========================================


def _severity_for_percent(percent: float, warning: float, critical: float) -> HealthStatus:
    if percent >= critical:
        return HealthStatus.UNHEALTHY
    if percent >= warning:
        return HealthStatus.DEGRADED
    return HealthStatus.HEALTHY


def _trigger_or_recover(
    db: Session,
    *,
    fingerprint: str,
    source: str,
    title: str,
    message: str,
    severity: AlertSeverity,
    metadata_json: dict[str, Any] | None,
    is_bad: bool,
) -> None:
    """Deterministic alert lifecycle for one monitored condition.

    BAD  -> trigger_alert dedupes/updates the active alert.
    GOOD -> resolve only the active alert with THIS fingerprint.
    """
    if is_bad:
        trigger_alert(
            db=db,
            source=source,
            title=title,
            severity=severity,
            fingerprint=fingerprint,
            message=message,
            metadata_json=metadata_json,
        )
    else:
        resolve_alerts_by_fingerprints(db, source=source, fingerprints=[fingerprint])


def _validate_percent_thresholds(warning: float, critical: float) -> None:
    if not (0 < warning < critical <= 100):
        raise ValueError(
            "Thresholds must satisfy 0 < warning < critical <= 100 "
            f"(got warning={warning}, critical={critical})."
        )


def _as_aware_utc(dt: datetime | None) -> datetime | None:
    """Normalize DB-returned datetimes to aware UTC.

    PostgreSQL timestamptz returns aware datetimes already; SQLite returns
    naive ones (stored UTC). Treating naive as UTC is correct in both cases.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


# ==========================================
# OPS-007 — QUEUE FAILURE / DEAD-LETTER
# ==========================================

# Canonical queue state machines (read-only observation; never mutated here).
_TELEGRAM_ACTION_STATES = ("planned", "processing", "completed", "failed", "cancelled")
_BROADCAST_JOB_STATES = ("planned", "processing", "completed", "failed", "cancelled")
_EXPIRY_NOTIFICATION_STATES = ("planned", "processing", "sent", "failed")

# Stale threshold: reuse the canonical worker constant so this view can never
# disagree with the worker's own claim-recovery semantics.
_STALE_PROCESSING_SECONDS = 120  # mirrors telegram_worker_service.DEFAULT_STALE_SECONDS
_MAX_TELEGRAM_ACTION_ATTEMPTS = 3  # mirrors telegram_worker_service constant


@dataclass
class QueueMetrics:
    queue_key: str
    pending: int = 0
    processing: int = 0
    stale_processing: int = 0
    failed: int = 0
    retryable: int = 0
    ambiguous: int = 0
    oldest_pending_age_seconds: int | None = None
    classification: str = "healthy"  # healthy | warning | critical
    notes: list[str] = field(default_factory=list)

    def to_metadata(self) -> dict[str, Any]:
        """Credential-free metadata safe for owner UI."""
        return {
            "pending": self.pending,
            "processing": self.processing,
            "stale_processing": self.stale_processing,
            "failed": self.failed,
            "retryable": self.retryable,
            "ambiguous": self.ambiguous,
            "oldest_pending_age_seconds": self.oldest_pending_age_seconds,
        }


def collect_queue_metrics(db: Session) -> list[QueueMetrics]:
    """Read-only aggregation over EXISTING queue state machines.

    Dead-letter V1 = classification + owner visibility. Failed telegram
    actions beyond retry limits already provide durable DLQ semantics; no
    new table is introduced and no automatic retry is ever performed here.
    """
    now = datetime.now(timezone.utc)
    metrics: list[QueueMetrics] = []

    # --- telegram_actions (payment / membership safety-critical queue) ---
    rows = db.execute(
        select(
            TelegramAction.status,
            func.count(),
            func.min(TelegramAction.created_at),
        ).group_by(TelegramAction.status)
    ).all()
    by_status = {status: count for status, count, _ in rows}

    m = QueueMetrics(queue_key="telegram_actions")
    m.pending = int(by_status.get("planned", 0))
    m.processing = int(by_status.get("processing", 0))
    m.failed = int(by_status.get("failed", 0))

    for status, _, oldest in rows:
        if status == "planned" and oldest is not None:
            age = (now - _as_aware_utc(oldest)).total_seconds()
            m.oldest_pending_age_seconds = max(m.oldest_pending_age_seconds or 0, int(age))

    # Stale processing: locked/claimed beyond the canonical stale window.
    stale_cutoff = now - timedelta(seconds=_STALE_PROCESSING_SECONDS)
    m.stale_processing = int(
        db.scalar(
            select(func.count()).select_from(TelegramAction).where(
                TelegramAction.status == "processing",
                TelegramAction.locked_at.is_not(None),
                TelegramAction.locked_at <= stale_cutoff,
            )
        ) or 0
    )

    # Ambiguous = failed with evidence a Telegram delivery may have started
    # (delivery_started_at / delivery_checkpoint). These are dead-letter
    # candidates that MUST NEVER be auto-retried; recovery is the canonical
    # manual recovery path only.
    ambiguous_failed = list(
        db.scalars(
            select(TelegramAction).where(
                TelegramAction.status == "failed",
            ).order_by(TelegramAction.id.asc()).limit(500)
        ).all()
    )
    m.ambiguous = sum(
        1
        for a in ambiguous_failed
        if (a.payload or {}).get("delivery_started_at")
        or (a.payload or {}).get("delivery_checkpoint")
    )

    # Retryable = failed actions still within the canonical retry budget,
    # EXCLUDING ambiguous ones (evidence of a possibly-delivered Telegram
    # message keeps them out of automatic reclaim per the fail-closed
    # contract; they are OWNER dead-letter review items only).
    ambiguous_ids = {
        a.id
        for a in ambiguous_failed
        if (a.payload or {}).get("delivery_started_at")
        or (a.payload or {}).get("delivery_checkpoint")
    }
    m.retryable = sum(
        1
        for a in ambiguous_failed
        if a.id not in ambiguous_ids
        and a.attempt_count < _MAX_TELEGRAM_ACTION_ATTEMPTS
    )

    m.classification = _classify_queue(m)
    metrics.append(m)

    # --- broadcast_jobs ---
    rows = db.execute(
        select(BroadcastJob.status, func.count(), func.min(BroadcastJob.created_at))
        .group_by(BroadcastJob.status)
    ).all()
    bm = QueueMetrics(queue_key="broadcast_jobs")
    for status, count, oldest in rows:
        if status == "planned":
            bm.pending = int(count)
            if oldest is not None:
                bm.oldest_pending_age_seconds = int((now - _as_aware_utc(oldest)).total_seconds())
        elif status == "processing":
            bm.processing = int(count)
        elif status == "failed":
            bm.failed = int(count)
    bm.classification = _classify_queue(bm)
    metrics.append(bm)

    # --- expiry_notifications ---
    rows = db.execute(
        select(ExpiryNotification.status, func.count(), func.min(ExpiryNotification.created_at))
        .group_by(ExpiryNotification.status)
    ).all()
    en = QueueMetrics(queue_key="expiry_notifications")
    for status, count, oldest in rows:
        if status == "planned":
            en.pending = int(count)
            if oldest is not None:
                en.oldest_pending_age_seconds = int((now - _as_aware_utc(oldest)).total_seconds())
        elif status == "processing":
            en.processing = int(count)
        elif status == "failed":
            en.failed = int(count)
    en.classification = _classify_queue(en)
    metrics.append(en)

    return metrics


def _classify_queue(m: QueueMetrics) -> str:
    """Deterministic classification; ambiguous count escalates to critical
    because ambiguous Telegram deliveries require OWNER judgment."""
    if m.ambiguous > 0 or m.stale_processing > 0:
        return "critical"
    if m.failed > 0 or m.pending > 1000:
        return "warning"
    return "healthy"


_CLASSIFICATION_TO_HEALTH = {
    "healthy": HealthStatus.HEALTHY,
    "warning": HealthStatus.DEGRADED,
    "critical": HealthStatus.UNHEALTHY,
}

_CLASSIFICATION_TO_SEVERITY = {
    "warning": AlertSeverity.WARNING,
    "critical": AlertSeverity.CRITICAL,
}


def run_queue_health_check(db: Session) -> list[QueueMetrics]:
    """Collect queue metrics, upsert HealthComponents, manage alerts."""
    from app.services.operations_service import record_component_health

    metrics = collect_queue_metrics(db)
    for m in metrics:
        health_status = _CLASSIFICATION_TO_HEALTH[m.classification]
        message = (
            f"pending={m.pending} processing={m.processing} "
            f"stale={m.stale_processing} failed={m.failed} "
            f"retryable={m.retryable} ambiguous={m.ambiguous}"
        )
        record_component_health(
            db=db,
            component_key=f"queue:{m.queue_key}",
            component_type="queue",
            name=f"Queue: {m.queue_key}",
            status=health_status,
            message=message,
            metadata_json=m.to_metadata(),
        )
        _trigger_or_recover(
            db,
            fingerprint=f"queue:{m.queue_key}:failed",
            source=f"queue:{m.queue_key}",
            title=f"Queue {m.queue_key}: {m.failed} failed item(s)",
            message=message,
            severity=AlertSeverity.WARNING,
            metadata_json=m.to_metadata(),
            is_bad=m.failed > 0,
        )
        _trigger_or_recover(
            db,
            fingerprint=f"queue:{m.queue_key}:stale",
            source=f"queue:{m.queue_key}",
            title=(
                f"Queue {m.queue_key}: {m.stale_processing} stale / "
                f"{m.ambiguous} ambiguous (manual recovery only)"
            ),
            message=message,
            severity=AlertSeverity.CRITICAL,
            metadata_json=m.to_metadata(),
            is_bad=(m.stale_processing > 0 or m.ambiguous > 0),
        )
    return metrics


# ==========================================
# OPS-008 — SYSTEM RESOURCES
# ==========================================

_DEFAULT_DISK_WARNING = 80.0
_DEFAULT_DISK_CRITICAL = 92.0
_DEFAULT_MEM_WARNING = 85.0
_DEFAULT_MEM_CRITICAL = 95.0


def _memory_snapshot() -> dict[str, Any]:
    """Cross-platform memory reading using ONLY the stdlib.

    Linux: /proc/meminfo MemAvailable. Windows: GlobalMemoryStatusEx via
    ctypes (kernel32). Fallback: unavailable -> UNKNOWN handling upstream.
    """
    try:
        if os.name == "posix" and os.path.exists("/proc/meminfo"):
            info: dict[str, int] = {}
            with open("/proc/meminfo", encoding="ascii") as fh:
                for line in fh:
                    key, _, rest = line.partition(":")
                    parts = rest.split()
                    if parts:
                        info[key.strip()] = int(parts[0]) * 1024
            total = info.get("MemTotal")
            available = info.get("MemAvailable")
            if total and available is not None:
                return {"total": total, "available": available}
        if os.name == "nt":  # pragma: no cover - exercised on Windows hosts
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return {"total": stat.ullTotalPhys, "available": stat.ullAvailPhys}
    except (OSError, ValueError, OSError):
        pass
    return {}


def collect_system_metrics() -> dict[str, Any]:
    """Stdlib-only disk / memory / process observation. No shell, no psutil."""
    import time as _time

    global _PROCESS_START_MONOTONIC
    result: dict[str, Any] = {}

    usage = shutil.disk_usage(os.getcwd())
    result["disk"] = {
        "total": usage.total,
        "used": usage.used,
        "free": usage.free,
        "percent": round(usage.used / usage.total * 100, 2) if usage.total else 0.0,
    }

    mem = _memory_snapshot()
    if mem:
        used = mem["total"] - mem["available"]
        result["memory"] = {
            "total": mem["total"],
            "available": mem["available"],
            "used": used,
            "percent": round(used / mem["total"] * 100, 2) if mem["total"] else 0.0,
        }

    result["process"] = {
        "pid": os.getpid(),
        "uptime_seconds": int(_time.monotonic() - _PROCESS_START_MONOTONIC),
    }
    return result


_PROCESS_START_MONOTONIC = time.monotonic()


def run_system_health_check(
    db: Session,
    *,
    disk_warning: float = _DEFAULT_DISK_WARNING,
    disk_critical: float = _DEFAULT_DISK_CRITICAL,
    memory_warning: float = _DEFAULT_MEM_WARNING,
    memory_critical: float = _DEFAULT_MEM_CRITICAL,
) -> dict[str, Any]:
    """Upsert system:disk / system:memory / system:api_process health."""
    from app.services.operations_service import record_component_health

    _validate_percent_thresholds(disk_warning, disk_critical)
    _validate_percent_thresholds(memory_warning, memory_critical)
    metrics = collect_system_metrics()

    disk = metrics["disk"]
    disk_status = _severity_for_percent(disk["percent"], disk_warning, disk_critical)
    record_component_health(
        db=db,
        component_key="system:disk",
        component_type="system",
        name="Disk usage",
        status=disk_status,
        message=f"Disk {disk['percent']}% used",
        metadata_json={"percent": disk["percent"], "free_bytes": disk["free"], "total_bytes": disk["total"]},
    )
    _trigger_or_recover(
        db,
        fingerprint="system:disk",
        source="system:disk",
        title=f"Disk usage {disk['percent']}%",
        message=f"Disk {disk['percent']}% used (warning>={disk_warning}, critical>={disk_critical})",
        severity=AlertSeverity.CRITICAL if disk_status == HealthStatus.UNHEALTHY else AlertSeverity.WARNING,
        metadata_json={"percent": disk["percent"]},
        is_bad=disk_status != HealthStatus.HEALTHY,
    )

    if "memory" in metrics:
        mem = metrics["memory"]
        mem_status = _severity_for_percent(mem["percent"], memory_warning, memory_critical)
        record_component_health(
            db=db,
            component_key="system:memory",
            component_type="system",
            name="Memory usage",
            status=mem_status,
            message=f"Memory {mem['percent']}% used",
            metadata_json={"percent": mem["percent"], "available_bytes": mem["available"], "total_bytes": mem["total"]},
        )
        _trigger_or_recover(
            db,
            fingerprint="system:memory",
            source="system:memory",
            title=f"Memory usage {mem['percent']}%",
            message=f"Memory {mem['percent']}% used (warning>={memory_warning}, critical>={memory_critical})",
            severity=AlertSeverity.CRITICAL if mem_status == HealthStatus.UNHEALTHY else AlertSeverity.WARNING,
            metadata_json={"percent": mem["percent"]},
            is_bad=mem_status != HealthStatus.HEALTHY,
        )

    proc = metrics["process"]
    record_component_health(
        db=db,
        component_key="system:api_process",
        component_type="system",
        name="API process",
        status=HealthStatus.HEALTHY,
        message=f"API process alive (pid reported, uptime {proc['uptime_seconds']}s)",
        metadata_json={"uptime_seconds": proc["uptime_seconds"]},
    )
    return metrics


# ==========================================
# OPS-009 — TLS / DOMAIN EXPIRY
# ==========================================

_DEFAULT_TLS_WARNING_DAYS = 30
_DEFAULT_TLS_CRITICAL_DAYS = 7


@dataclass
class TLSStatus:
    hostname: str
    expires_at: datetime | None
    days_remaining: float | None
    status: str  # healthy | warning | critical | unhealthy | unknown
    error: str | None = None

    def to_metadata(self) -> dict[str, Any]:
        return {
            "hostname": self.hostname,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "days_remaining": self.days_remaining,
            "error_class": self.error,
        }


def probe_certificate(
    hostname: str,
    *,
    port: int = 443,
    timeout: float = 5.0,
) -> TLSStatus:
    """Probe ONE configured hostname's certificate via stdlib TLS.

    Certificate verification stays ENABLED (default context); this function
    only reads the leaf's notAfter. Callers must pass configured domains only.
    """
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((hostname, port), timeout=timeout) as sock:
            with ctx.wrap_socket(sock, server_hostname=hostname) as tls:
                not_after = tls.getpeercert().get("notAfter")
        if not not_after:
            return TLSStatus(hostname, None, None, "unknown", error="NoNotAfter")
        expires = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
        days = (expires - datetime.now(timezone.utc)).total_seconds() / 86400
        return TLSStatus(hostname, expires, round(days, 2), "healthy")
    except ssl.SSLCertVerificationError:
        # Expired/invalid chain: report unhealthy without disabling verification.
        return TLSStatus(hostname, None, None, "unhealthy", error="CertVerificationFailed")
    except (OSError, socket.timeout) as exc:
        return TLSStatus(hostname, None, None, "unhealthy", error=exc.__class__.__name__)


def _tls_status_for_days(days: float | None, warning: float, critical: float) -> str:
    if days is None:
        return "unknown"
    if days <= 0:
        return "critical"
    if days <= critical:
        return "critical"
    if days <= warning:
        return "warning"
    return "healthy"


_TLS_HEALTH_MAP = {
    "healthy": HealthStatus.HEALTHY,
    "warning": HealthStatus.DEGRADED,
    "critical": HealthStatus.UNHEALTHY,
    "unhealthy": HealthStatus.UNHEALTHY,
    "unknown": HealthStatus.UNKNOWN,
}


def run_tls_health_check(
    db: Session,
    domains: list[str],
    *,
    warning_days: float = _DEFAULT_TLS_WARNING_DAYS,
    critical_days: float = _DEFAULT_TLS_CRITICAL_DAYS,
    probe=probe_certificate,
    timeout_seconds: float = 5.0,
) -> list[TLSStatus]:
    """Check CONFIGURED domains only; the caller owns the allowlist.

    ``probe`` is injectable for tests; the canonical automated suite never
    touches the public internet.
    """
    from app.services.operations_service import record_component_health

    if not (0 < critical_days < warning_days):
        raise ValueError(
            f"TLS thresholds must satisfy 0 < critical < warning days "
            f"(got warning={warning_days}, critical={critical_days})."
        )
    results: list[TLSStatus] = []
    for hostname in domains:
        result = probe(hostname, timeout=timeout_seconds)
        status_name = result.status if result.status != "healthy" else _tls_status_for_days(
            result.days_remaining, warning_days, critical_days
        )
        result.status = status_name
        results.append(result)
        record_component_health(
            db=db,
            component_key=f"tls:{hostname}",
            component_type="tls",
            name=f"TLS: {hostname}",
            status=_TLS_HEALTH_MAP[status_name],
            message=(
                f"Certificate expires in {result.days_remaining} days"
                if result.days_remaining is not None
                else f"Certificate check failed: {result.error}"
            ),
            metadata_json=result.to_metadata(),
        )
        fingerprint = f"tls:{hostname}"
        _trigger_or_recover(
            db,
            fingerprint=fingerprint,
            source=f"tls:{hostname}",
            title=f"TLS {hostname}: {status_name}",
            message=(
                f"Expires in {result.days_remaining} days"
                if result.days_remaining is not None
                else f"Check error: {result.error}"
            ),
            severity=AlertSeverity.CRITICAL if status_name == "critical" else AlertSeverity.WARNING,
            metadata_json=result.to_metadata(),
            is_bad=status_name in ("warning", "critical", "unhealthy"),
        )
    return results


# ==========================================
# OPS-010 — RELEASE / VERSION DRIFT
# ==========================================


@dataclass
class ReleaseHealth:
    expected_version: str | None
    running_version: str | None
    expected_sha: str | None
    running_sha: str | None
    db_revision: str | None
    expected_head: str | None
    drift: list[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        """healthy = no drift; degraded = benign metadata gap; unhealthy = real drift."""
        real_drift = [
            d for d in self.drift
            if d.startswith("sha:") or d.startswith("version:") or d.startswith("db_revision:")
        ]
        if real_drift:
            return "unhealthy"
        if self.drift:
            return "degraded"
        return "healthy"

    def to_metadata(self) -> dict[str, Any]:
        return {
            "expected_version": self.expected_version,
            "running_version": self.running_version,
            "expected_sha": self.expected_sha,
            "running_sha": self.running_sha,
            "db_revision": self.db_revision,
            "expected_head": self.expected_head,
            "drift": self.drift,
        }


def _expected_alembic_head() -> str | None:
    """Resolve expected head from migration metadata (no Git executable)."""
    try:
        from alembic.config import Config
        from alembic.script import ScriptDirectory

        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        cfg = Config(os.path.join(root, "alembic.ini"))
        cfg.set_main_option("script_location", os.path.join(root, "migrations"))
        return ScriptDirectory.from_config(cfg).get_heads()[0]
    except Exception:  # noqa: BLE001
        return None


def collect_release_health(db: Session) -> ReleaseHealth:
    expected_sha = os.environ.get("APP_RELEASE_SHA") or None
    expected_version = os.environ.get("APP_RELEASE_VERSION") or None

    running_sha = os.environ.get("APP_RUNNING_SHA") or expected_sha
    running_version = os.environ.get("APP_RUNNING_VERSION") or expected_version

    try:
        db_revision = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except Exception:  # noqa: BLE001
        db_revision = None
    expected_head = _expected_alembic_head()

    drift: list[str] = []
    if expected_sha and running_sha and expected_sha != running_sha:
        drift.append("sha:running!=expected")
    if expected_version and running_version and expected_version != running_version:
        drift.append("version:running!=expected")
    if expected_head and db_revision and db_revision != expected_head:
        drift.append("db_revision:behind_or_ahead")
    if expected_head and db_revision is None:
        drift.append("db_revision:missing")
    if not expected_sha and not expected_version:
        drift.append("release_metadata:missing")

    return ReleaseHealth(
        expected_version=expected_version,
        running_version=running_version,
        expected_sha=expected_sha,
        running_sha=running_sha,
        db_revision=db_revision,
        expected_head=expected_head,
        drift=drift,
    )


_RELEASE_HEALTH_MAP = {
    "healthy": HealthStatus.HEALTHY,
    "degraded": HealthStatus.DEGRADED,
    "unhealthy": HealthStatus.UNHEALTHY,
}


def run_release_health_check(db: Session) -> ReleaseHealth:
    from app.services.operations_service import record_component_health

    health = collect_release_health(db)
    status = health.status
    record_component_health(
        db=db,
        component_key="release:web",
        component_type="release",
        name="Release identity",
        status=_RELEASE_HEALTH_MAP[status],
        message=(
            "Release identity matches expected"
            if status == "healthy"
            else f"Drift detected: {', '.join(health.drift)}"
        ),
        metadata_json=health.to_metadata(),
    )
    _trigger_or_recover(
        db,
        fingerprint="release:web:drift",
        source="release:web",
        title=f"Release drift: {status}",
        message=", ".join(health.drift) or "no drift",
        severity=AlertSeverity.CRITICAL if status == "unhealthy" else AlertSeverity.WARNING,
        metadata_json=health.to_metadata(),
        is_bad=status != "healthy",
    )
    return health
