import hashlib
import secrets
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.admin_user import AdminUser
from app.models.audit_log import AuditLog
from app.models.bot_registry import BotRegistry, BotStatus
from app.models.operations import (
    AlertSeverity,
    AlertStatus,
    HealthComponent,
    HealthStatus,
    IncidentSeverity,
    IncidentStatus,
    OperationalAlert,
    OperationalIncident,
)
from app.schemas.operations import (
    AlertData,
    HealthComponentData,
    HealthSummaryData,
    IncidentData,
)


def _to_health_data(c: HealthComponent) -> HealthComponentData:
    return HealthComponentData(
        id=c.id,
        component_key=c.component_key,
        component_type=c.component_type,
        name=c.name,
        status=c.status.value,
        message=c.message,
        last_checked_at=c.last_checked_at,
        last_seen_at=c.last_seen_at,
        status_changed_at=c.status_changed_at,
        consecutive_failures=c.consecutive_failures,
        metadata_json=c.metadata_json,
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


def _to_alert_data(a: OperationalAlert) -> AlertData:
    return AlertData(
        id=a.id,
        source=a.source,
        fingerprint=a.fingerprint,
        severity=a.severity.value,
        status=a.status.value,
        title=a.title,
        message=a.message,
        occurrence_count=a.occurrence_count,
        opened_at=a.opened_at,
        last_seen_at=a.last_seen_at,
        acknowledged_at=a.acknowledged_at,
        acknowledged_by_id=a.acknowledged_by_id,
        resolved_at=a.resolved_at,
        resolved_by_id=a.resolved_by_id,
        resolution_note=a.resolution_note,
        metadata_json=a.metadata_json,
        created_at=a.created_at,
        updated_at=a.updated_at,
    )


def _to_incident_data(i: OperationalIncident) -> IncidentData:
    return IncidentData(
        id=i.id,
        incident_number=i.incident_number,
        title=i.title,
        description=i.description,
        severity=i.severity.value,
        status=i.status.value,
        source=i.source,
        alert_id=i.alert_id,
        opened_at=i.opened_at,
        acknowledged_at=i.acknowledged_at,
        acknowledged_by_id=i.acknowledged_by_id,
        resolved_at=i.resolved_at,
        resolved_by_id=i.resolved_by_id,
        resolution_note=i.resolution_note,
        metadata_json=i.metadata_json,
        created_at=i.created_at,
        updated_at=i.updated_at,
    )


# ==========================================
# HEALTH SERVICES
# ==========================================

def record_component_health(
    db: Session,
    component_key: str,
    component_type: str,
    name: str | None = None,
    status: HealthStatus = HealthStatus.UNKNOWN,
    message: str | None = None,
    metadata_json: dict[str, Any] | None = None,
) -> HealthComponent:
    now = datetime.now(timezone.utc)
    component = db.scalar(
        select(HealthComponent).where(HealthComponent.component_key == component_key)
    )

    if component is None:
        component = HealthComponent(
            component_key=component_key,
            component_type=component_type,
            name=name or component_key.replace("_", " ").title(),
            status=status,
            message=message,
            last_checked_at=now,
            last_seen_at=now if status == HealthStatus.HEALTHY else None,
            status_changed_at=now,
            consecutive_failures=0 if status == HealthStatus.HEALTHY else 1,
            metadata_json=metadata_json,
        )
        db.add(component)
    else:
        if name:
            component.name = name
        component.component_type = component_type
        if component.status != status:
            component.status = status
            component.status_changed_at = now

        component.last_checked_at = now
        if status == HealthStatus.HEALTHY:
            component.last_seen_at = now
            component.consecutive_failures = 0
        else:
            component.consecutive_failures += 1

        component.message = message
        if metadata_json is not None:
            component.metadata_json = metadata_json

    db.commit()
    db.refresh(component)

    # Health-alert coupling: auto-create/update or auto-resolve alerts
    if status == HealthStatus.UNHEALTHY:
        trigger_alert(
            db=db,
            source=component.component_key,
            title=f"Komponen {component.name} mengalami gangguan (UNHEALTHY)",
            severity=AlertSeverity.CRITICAL,
            fingerprint=f"health_{component.component_key}_unhealthy",
            message=message or "Komponen dilaporkan unhealthy",
        )
    elif status == HealthStatus.DEGRADED:
        trigger_alert(
            db=db,
            source=component.component_key,
            title=f"Komponen {component.name} mengalami penurunan kinerja (DEGRADED)",
            severity=AlertSeverity.WARNING,
            fingerprint=f"health_{component.component_key}_degraded",
            message=message or "Komponen dilaporkan degraded",
        )
    elif status == HealthStatus.HEALTHY:
        # Auto-resolve any active health alerts for this component
        _auto_resolve_health_alerts(db, component.component_key)

    return component


def _auto_resolve_health_alerts(db: Session, component_key: str) -> None:
    now = datetime.now(timezone.utc)
    active_alerts = list(
        db.scalars(
            select(OperationalAlert).where(
                OperationalAlert.source == component_key,
                OperationalAlert.fingerprint.in_([
                    f"health_{component_key}_unhealthy",
                    f"health_{component_key}_degraded",
                ]),
                OperationalAlert.status != AlertStatus.RESOLVED,
            )
        ).all()
    )
    for alert in active_alerts:
        alert.status = AlertStatus.RESOLVED
        alert.resolved_at = now
        alert.resolution_note = "Auto-resolved: komponen kembali sehat (healthy)."
    if active_alerts:
        db.commit()


def record_bot_heartbeat_health(
    db: Session,
    bot: BotRegistry,
    status: BotStatus,
) -> HealthComponent:
    status_map = {
        BotStatus.ONLINE: HealthStatus.HEALTHY,
        BotStatus.DEGRADED: HealthStatus.DEGRADED,
        BotStatus.OFFLINE: HealthStatus.UNHEALTHY,
        BotStatus.UNKNOWN: HealthStatus.UNKNOWN,
    }
    mapped_status = status_map.get(status, HealthStatus.UNKNOWN)
    message = f"Heartbeat received: status {status.value}"
    metadata = {
        "bot_id": bot.id,
        "bot_key": bot.bot_key,
        "bot_type": bot.bot_type.value,
        "telegram_bot_id": bot.telegram_bot_id,
        "username": bot.username,
    }
    return record_component_health(
        db=db,
        component_key=f"bot:{bot.bot_key}",
        component_type="bot",
        name=f"Bot: {bot.name}",
        status=mapped_status,
        message=message,
        metadata_json=metadata,
    )


def sync_bot_registry_health(db: Session) -> None:
    from app.services.bot_registry_service import effective_bot_status, list_bots

    bots = list_bots(db)
    for bot in bots:
        if not bot.is_active:
            continue
        eff_status = effective_bot_status(bot)
        record_bot_heartbeat_health(db, bot, eff_status)


def check_database_health(db: Session) -> HealthComponent:
    now = datetime.now(timezone.utc)
    try:
        db.execute(text("SELECT 1"))
        return record_component_health(
            db=db,
            component_key="database:primary",
            component_type="database",
            name="Primary PostgreSQL",
            status=HealthStatus.HEALTHY,
            message="Database connection active and responsive",
        )
    except Exception as exc:
        return record_component_health(
            db=db,
            component_key="database:primary",
            component_type="database",
            name="Primary PostgreSQL",
            status=HealthStatus.UNHEALTHY,
            message=f"Database check failed: {exc.__class__.__name__}",
        )


def list_health_components(
    db: Session,
    component_type: str | None = None,
    status: HealthStatus | None = None,
) -> list[HealthComponent]:
    query = select(HealthComponent).order_by(HealthComponent.component_key.asc())
    if component_type:
        query = query.where(HealthComponent.component_type == component_type)
    if status:
        query = query.where(HealthComponent.status == status)
    return list(db.scalars(query).all())


def get_health_summary(db: Session) -> HealthSummaryData:
    sync_bot_registry_health(db)
    check_database_health(db)

    components = list_health_components(db)

    healthy_count = sum(1 for c in components if c.status == HealthStatus.HEALTHY)
    degraded_count = sum(1 for c in components if c.status == HealthStatus.DEGRADED)
    unhealthy_count = sum(1 for c in components if c.status == HealthStatus.UNHEALTHY)
    unknown_count = sum(1 for c in components if c.status == HealthStatus.UNKNOWN)

    if unhealthy_count > 0:
        overall_status = "unhealthy"
    elif degraded_count > 0:
        overall_status = "degraded"
    elif unknown_count > 0 and healthy_count == 0:
        overall_status = "unknown"
    else:
        overall_status = "healthy"

    active_alerts_count = db.scalar(
        select(func.count()).select_from(OperationalAlert).where(
            OperationalAlert.status != AlertStatus.RESOLVED
        )
    ) or 0

    open_incidents_count = db.scalar(
        select(func.count()).select_from(OperationalIncident).where(
            OperationalIncident.status != IncidentStatus.RESOLVED
        )
    ) or 0

    return HealthSummaryData(
        overall_status=overall_status,
        total_components=len(components),
        healthy_count=healthy_count,
        degraded_count=degraded_count,
        unhealthy_count=unhealthy_count,
        unknown_count=unknown_count,
        active_alerts_count=active_alerts_count,
        open_incidents_count=open_incidents_count,
        components=[_to_health_data(c) for c in components],
    )


# ==========================================
# ALERT SERVICES (OPS-002)
# ==========================================

_SEVERITY_ORDER = {
    AlertSeverity.INFO: 1,
    AlertSeverity.WARNING: 2,
    AlertSeverity.CRITICAL: 3,
}


def trigger_alert(
    db: Session,
    source: str,
    title: str,
    severity: AlertSeverity = AlertSeverity.WARNING,
    fingerprint: str | None = None,
    message: str | None = None,
    metadata_json: dict[str, Any] | None = None,
) -> tuple[OperationalAlert, bool]:
    now = datetime.now(timezone.utc)
    source_clean = source.strip()
    title_clean = title.strip()

    if not fingerprint:
        fingerprint = hashlib.sha256(
            f"{source_clean}:{title_clean}".encode("utf-8")
        ).hexdigest()[:32]
    else:
        fingerprint = fingerprint.strip()

    # Search for an existing active/acknowledged alert with the same fingerprint
    existing_alert = db.scalar(
        select(OperationalAlert).where(
            OperationalAlert.source == source_clean,
            OperationalAlert.fingerprint == fingerprint,
            OperationalAlert.status != AlertStatus.RESOLVED,
        )
    )

    if existing_alert is not None:
        # Deduplication / idempotency: update existing active alert, increment count
        existing_alert.occurrence_count += 1
        existing_alert.last_seen_at = now

        # Escalate severity if new severity is higher
        if _SEVERITY_ORDER.get(severity, 1) > _SEVERITY_ORDER.get(existing_alert.severity, 1):
            existing_alert.severity = severity

        if message:
            existing_alert.message = message
        if metadata_json:
            existing_alert.metadata_json = metadata_json

        db.commit()
        db.refresh(existing_alert)
        return existing_alert, False

    # Create new alert. The partial unique index
    # uq_operational_alerts_active_fingerprint makes two concurrent
    # creations mutually exclusive; the loser retries and takes the
    # dedupe path above instead of raising IntegrityError.
    new_alert = OperationalAlert(
        source=source_clean,
        fingerprint=fingerprint,
        severity=severity,
        status=AlertStatus.ACTIVE,
        title=title_clean,
        message=message,
        occurrence_count=1,
        opened_at=now,
        last_seen_at=now,
        metadata_json=metadata_json,
    )
    db.add(new_alert)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing_alert = db.scalar(
            select(OperationalAlert).where(
                OperationalAlert.source == source_clean,
                OperationalAlert.fingerprint == fingerprint,
                OperationalAlert.status != AlertStatus.RESOLVED,
            )
        )
        if existing_alert is None:
            raise
        existing_alert.occurrence_count += 1
        existing_alert.last_seen_at = now
        if _SEVERITY_ORDER.get(severity, 1) > _SEVERITY_ORDER.get(existing_alert.severity, 1):
            existing_alert.severity = severity
        if message:
            existing_alert.message = message
        if metadata_json:
            existing_alert.metadata_json = metadata_json
        db.commit()
        db.refresh(existing_alert)
        return existing_alert, False
    db.refresh(new_alert)
    return new_alert, True


def resolve_alerts_by_fingerprints(
    db: Session,
    *,
    source: str,
    fingerprints: list[str],
    resolution_note: str = "Auto-resolved: monitored condition returned to healthy.",
) -> int:
    """Deterministically resolve ACTIVE/ACKNOWLEDGED alerts for the given
    source + exact fingerprints. Never touches unrelated alerts.
    Returns the number of alerts resolved. Idempotent: re-running on an
    already-healthy condition resolves zero rows."""
    if not fingerprints:
        return 0
    now = datetime.now(timezone.utc)
    alerts = list(
        db.scalars(
            select(OperationalAlert).where(
                OperationalAlert.source == source,
                OperationalAlert.fingerprint.in_(fingerprints),
                OperationalAlert.status != AlertStatus.RESOLVED,
            )
        ).all()
    )
    for alert in alerts:
        alert.status = AlertStatus.RESOLVED
        alert.resolved_at = now
        alert.resolution_note = resolution_note
    if alerts:
        db.commit()
    return len(alerts)


def acknowledge_alert(
    db: Session,
    alert_id: int,
    admin_user: AdminUser,
    note: str | None = None,
) -> OperationalAlert:
    alert = db.get(OperationalAlert, alert_id)
    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert tidak ditemukan.",
        )

    if alert.status == AlertStatus.RESOLVED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Alert sudah resolved, tidak dapat di-acknowledge.",
        )

    # Idempotent acknowledgement
    if alert.status == AlertStatus.ACKNOWLEDGED:
        return alert

    now = datetime.now(timezone.utc)
    alert.status = AlertStatus.ACKNOWLEDGED
    alert.acknowledged_at = now
    alert.acknowledged_by_id = admin_user.id
    if note:
        alert.resolution_note = f"[ACK] {note}"

    db.add(
        AuditLog(
            admin_user_id=admin_user.id,
            action="operations.alert.acknowledge",
            resource_type="operational_alert",
            resource_id=str(alert.id),
            description=f"Alert acknowledged: {alert.title}",
            details={"severity": alert.severity.value, "note": note},
        )
    )
    db.commit()
    db.refresh(alert)
    return alert


def resolve_alert(
    db: Session,
    alert_id: int,
    admin_user: AdminUser,
    resolution_note: str,
) -> OperationalAlert:
    alert = db.get(OperationalAlert, alert_id)
    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert tidak ditemukan.",
        )

    # Idempotent resolution
    if alert.status == AlertStatus.RESOLVED:
        return alert

    now = datetime.now(timezone.utc)
    alert.status = AlertStatus.RESOLVED
    alert.resolved_at = now
    alert.resolved_by_id = admin_user.id
    alert.resolution_note = resolution_note.strip()

    db.add(
        AuditLog(
            admin_user_id=admin_user.id,
            action="operations.alert.resolve",
            resource_type="operational_alert",
            resource_id=str(alert.id),
            description=f"Alert resolved: {alert.title}",
            details={"resolution_note": resolution_note.strip()},
        )
    )
    db.commit()
    db.refresh(alert)
    return alert


def list_alerts(
    db: Session,
    status: AlertStatus | None = None,
    severity: AlertSeverity | None = None,
    source: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[OperationalAlert], int]:
    query = select(OperationalAlert)
    count_query = select(func.count()).select_from(OperationalAlert)

    if status is not None:
        query = query.where(OperationalAlert.status == status)
        count_query = count_query.where(OperationalAlert.status == status)
    if severity is not None:
        query = query.where(OperationalAlert.severity == severity)
        count_query = count_query.where(OperationalAlert.severity == severity)
    if source is not None:
        query = query.where(OperationalAlert.source == source)
        count_query = count_query.where(OperationalAlert.source == source)

    total = db.scalar(count_query) or 0
    query = query.order_by(OperationalAlert.last_seen_at.desc()).offset(offset).limit(limit)
    items = list(db.scalars(query).all())
    return items, total


# ==========================================
# INCIDENT SERVICES (OPS-003)
# ==========================================

def _generate_incident_number(db: Session) -> str:
    today_str = datetime.now(timezone.utc).strftime("%Y%m%d")
    prefix = f"INC-{today_str}-"
    # Find count of incidents today for sequential number
    count_today = db.scalar(
        select(func.count()).select_from(OperationalIncident).where(
            OperationalIncident.incident_number.like(f"{prefix}%")
        )
    ) or 0
    seq = count_today + 1
    candidate = f"{prefix}{seq:04d}"
    # Guarantee uniqueness
    existing = db.scalar(
        select(OperationalIncident).where(OperationalIncident.incident_number == candidate)
    )
    if existing:
        candidate = f"{prefix}{seq:04d}-{secrets.token_hex(2).upper()}"
    return candidate


def create_incident(
    db: Session,
    title: str,
    source: str,
    severity: IncidentSeverity = IncidentSeverity.WARNING,
    description: str | None = None,
    alert_id: int | None = None,
    metadata_json: dict[str, Any] | None = None,
    admin_user: AdminUser | None = None,
) -> OperationalIncident:
    now = datetime.now(timezone.utc)

    if alert_id is not None:
        alert = db.get(OperationalAlert, alert_id)
        if alert is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Related alert ID {alert_id} tidak ditemukan.",
            )

    incident_number = _generate_incident_number(db)
    incident = OperationalIncident(
        incident_number=incident_number,
        title=title.strip(),
        description=description.strip() if description else None,
        severity=severity,
        status=IncidentStatus.OPEN,
        source=source.strip(),
        alert_id=alert_id,
        opened_at=now,
        metadata_json=metadata_json,
    )
    db.add(incident)

    if admin_user:
        db.flush()
        db.add(
            AuditLog(
                admin_user_id=admin_user.id,
                action="operations.incident.create",
                resource_type="operational_incident",
                resource_id=str(incident.id),
                description=f"Incident dibuka: {incident.incident_number} - {incident.title}",
                details={"severity": severity.value, "source": source},
            )
        )

    db.commit()
    db.refresh(incident)
    return incident


def acknowledge_incident(
    db: Session,
    incident_id: int,
    admin_user: AdminUser,
    note: str | None = None,
) -> OperationalIncident:
    incident = db.get(OperationalIncident, incident_id)
    if incident is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incident tidak ditemukan.",
        )

    if incident.status == IncidentStatus.RESOLVED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incident sudah resolved, tidak dapat di-acknowledge.",
        )

    # Idempotent acknowledgement
    if incident.status == IncidentStatus.ACKNOWLEDGED:
        return incident

    now = datetime.now(timezone.utc)
    incident.status = IncidentStatus.ACKNOWLEDGED
    incident.acknowledged_at = now
    incident.acknowledged_by_id = admin_user.id
    if note:
        incident.resolution_note = f"[ACK] {note}"

    db.add(
        AuditLog(
            admin_user_id=admin_user.id,
            action="operations.incident.acknowledge",
            resource_type="operational_incident",
            resource_id=str(incident.id),
            description=f"Incident di-acknowledge: {incident.incident_number}",
            details={"note": note},
        )
    )
    db.commit()
    db.refresh(incident)
    return incident


def resolve_incident(
    db: Session,
    incident_id: int,
    admin_user: AdminUser,
    resolution_note: str,
) -> OperationalIncident:
    incident = db.get(OperationalIncident, incident_id)
    if incident is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incident tidak ditemukan.",
        )

    # Idempotent resolution
    if incident.status == IncidentStatus.RESOLVED:
        return incident

    now = datetime.now(timezone.utc)
    incident.status = IncidentStatus.RESOLVED
    incident.resolved_at = now
    incident.resolved_by_id = admin_user.id
    incident.resolution_note = resolution_note.strip()

    db.add(
        AuditLog(
            admin_user_id=admin_user.id,
            action="operations.incident.resolve",
            resource_type="operational_incident",
            resource_id=str(incident.id),
            description=f"Incident di-resolve: {incident.incident_number}",
            details={"resolution_note": resolution_note.strip()},
        )
    )
    db.commit()
    db.refresh(incident)
    return incident


def list_incidents(
    db: Session,
    status: IncidentStatus | None = None,
    severity: IncidentSeverity | None = None,
    source: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[OperationalIncident], int]:
    query = select(OperationalIncident)
    count_query = select(func.count()).select_from(OperationalIncident)

    if status is not None:
        query = query.where(OperationalIncident.status == status)
        count_query = count_query.where(OperationalIncident.status == status)
    if severity is not None:
        query = query.where(OperationalIncident.severity == severity)
        count_query = count_query.where(OperationalIncident.severity == severity)
    if source is not None:
        query = query.where(OperationalIncident.source == source)
        count_query = count_query.where(OperationalIncident.source == source)

    total = db.scalar(count_query) or 0
    query = query.order_by(OperationalIncident.opened_at.desc()).offset(offset).limit(limit)
    items = list(db.scalars(query).all())
    return items, total
