import enum
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.models.base import Base


class HealthStatus(str, enum.Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class AlertSeverity(str, enum.Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class AlertStatus(str, enum.Enum):
    ACTIVE = "active"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class IncidentSeverity(str, enum.Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"

class IncidentStatus(str, enum.Enum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class HealthComponent(Base):
    __tablename__ = "health_components"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    component_key: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        index=True,
    )
    component_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[HealthStatus] = mapped_column(
        Enum(HealthStatus, name="health_status"),
        nullable=False,
        default=HealthStatus.UNKNOWN,
        index=True,
    )
    message: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_seen_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    status_changed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    consecutive_failures: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class OperationalAlert(Base):
    __tablename__ = "operational_alerts"

    __table_args__ = (
        # AlertStatus is stored as member names on native PostgreSQL enums
        # (ACTIVE / ACKNOWLEDGED / RESOLVED), so the partial predicate must
        # spell member names. Non-resolved = ACTIVE or ACKNOWLEDGED.
        Index(
            "uq_operational_alerts_active_fingerprint",
            "source",
            "fingerprint",
            unique=True,
            postgresql_where=text("status IN ('ACTIVE', 'ACKNOWLEDGED')"),
        ),
        Index("ix_operational_alerts_opened_at", "opened_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    fingerprint: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    severity: Mapped[AlertSeverity] = mapped_column(
        Enum(AlertSeverity, name="alert_severity"),
        nullable=False,
        default=AlertSeverity.WARNING,
        index=True,
    )
    status: Mapped[AlertStatus] = mapped_column(
        Enum(AlertStatus, name="alert_status"),
        nullable=False,
        default=AlertStatus.ACTIVE,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurrence_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )
    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    acknowledged_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("admin_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    resolved_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("admin_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class OperationalIncident(Base):
    __tablename__ = "operational_incidents"

    __table_args__ = (
        Index("ix_operational_incidents_opened_at", "opened_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    incident_number: Mapped[str] = mapped_column(
        String(32),
        unique=True,
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    severity: Mapped[IncidentSeverity] = mapped_column(
        Enum(IncidentSeverity, name="incident_severity"),
        nullable=False,
        default=IncidentSeverity.WARNING,
        index=True,
    )
    status: Mapped[IncidentStatus] = mapped_column(
        Enum(IncidentStatus, name="incident_status"),
        nullable=False,
        default=IncidentStatus.OPEN,
        index=True,
    )
    source: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    alert_id: Mapped[int | None] = mapped_column(
        ForeignKey("operational_alerts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    acknowledged_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("admin_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    resolved_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("admin_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class MonitorDeliveryStatus(str, enum.Enum):
    """Delivery state of one monitor-bot alert notification.

    Best-effort at-least-once: SENT means Telegram acknowledged receipt.
    FAILED/AMBIGUOUS remain observable and may be retried after
    next_retry_at; ambiguous sends never blind-resend in a tight loop.
    """

    SENT = "sent"
    FAILED = "failed"
    AMBIGUOUS = "ambiguous"


class MonitorAlertDelivery(Base):
    """Durable dedupe checkpoint for monitor-bot alert notifications.

    One row per (alert_id, chat_id): the same alert is never re-sent to
    the same operator chat once SENT. Restart-safe: SENT rows persist.
    Only exception class names are stored in last_error, never tokens,
    URLs, or message content.
    """

    __tablename__ = "monitor_alert_deliveries"

    __table_args__ = (
        Index("ix_monitor_alert_deliveries_alert_id", "alert_id"),
        Index("ix_monitor_alert_deliveries_chat_id", "chat_id"),
        Index("ix_monitor_alert_deliveries_status", "status"),
        Index(
            "uq_monitor_alert_deliveries_alert_chat",
            "alert_id",
            "chat_id",
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    alert_id: Mapped[int] = mapped_column(
        ForeignKey("operational_alerts.id", ondelete="CASCADE"),
        nullable=False,
    )
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[MonitorDeliveryStatus] = mapped_column(
        Enum(MonitorDeliveryStatus, name="monitor_delivery_status"),
        nullable=False,
        default=MonitorDeliveryStatus.FAILED,
        # indexed via __table_args__ (ix_monitor_alert_deliveries_status)
    )
    attempt_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    next_retry_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_error: Mapped[str | None] = mapped_column(String(100), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class BackupStatus(str, enum.Enum):
    """Lifecycle of one backup artifact. Explicit, deterministic states."""

    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class OffServerStatus(str, enum.Enum):
    """Off-server upload state. PENDING until a provider proves the upload."""

    PENDING = "pending"
    UPLOADED = "uploaded"
    FAILED = "failed"
    SKIPPED = "skipped"


class BackupKind(str, enum.Enum):
    """Which backup subsystem produced the artifact."""

    POSTGRES_CUSTOM = "postgres_custom"


class BackupRecord(Base):
    """Persistent operational record of one PostgreSQL backup artifact.

    Safety invariants:
    - never stores credentials (password/token live only in DATABASE_URL
      / provider configuration at runtime);
    - ``local_path`` stores a FILENAME relative to the configured backup
      directory, never an absolute filesystem path;
    - ``error_summary`` carries exception class names / short messages,
      never connection strings.
    """

    __tablename__ = "backup_records"

    __table_args__ = (
        Index("ix_backup_records_created_at", "created_at"),
        Index("ix_backup_records_status", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    backup_key: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )
    kind: Mapped[BackupKind] = mapped_column(
        Enum(BackupKind, name="backup_kind"),
        nullable=False,
        default=BackupKind.POSTGRES_CUSTOM,
    )
    status: Mapped[BackupStatus] = mapped_column(
        Enum(BackupStatus, name="backup_status"),
        nullable=False,
        default=BackupStatus.RUNNING,
        # indexed via __table_args__ (ix_backup_records_status)
    )
    database_name: Mapped[str] = mapped_column(String(100), nullable=False)
    database_host: Mapped[str] = mapped_column(String(100), nullable=False)
    database_port: Mapped[int] = mapped_column(Integer, nullable=False)
    database_user: Mapped[str] = mapped_column(String(100), nullable=False)
    filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    checksum_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    format: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="custom",
    )
    alembic_revision: Mapped[str | None] = mapped_column(String(64), nullable=True)
    offserver_status: Mapped[OffServerStatus] = mapped_column(
        Enum(OffServerStatus, name="offserver_status"),
        nullable=False,
        default=OffServerStatus.PENDING,
    )
    offserver_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    restore_tested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
