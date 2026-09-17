from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.config import settings

from app.auth.rbac import require_admin_or_owner, require_owner
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.models.operations import AlertSeverity, AlertStatus, HealthStatus, IncidentSeverity, IncidentStatus
from app.schemas.common import ApiResponse
from app.schemas.operations import (
    AlertAcknowledgeRequest,
    AlertCreateRequest,
    AlertData,
    AlertResolveRequest,
    HealthComponentData,
    HealthComponentRecordRequest,
    HealthSummaryData,
    IncidentAcknowledgeRequest,
    IncidentCreateRequest,
    IncidentData,
    IncidentResolveRequest,
)
from app.services.operations_service import (
    _to_alert_data,
    _to_health_data,
    _to_incident_data,
    acknowledge_alert,
    acknowledge_incident,
    create_incident,
    get_health_summary,
    list_alerts,
    list_health_components,
    list_incidents,
    record_component_health,
    resolve_alert,
    resolve_incident,
    trigger_alert,
)

router = APIRouter(prefix="/operations", tags=["operations"])


# ==========================================
# HEALTH ENDPOINTS
# ==========================================

@router.get("/health/summary", response_model=ApiResponse[HealthSummaryData])
def get_operations_health_summary(
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[HealthSummaryData]:
    data = get_health_summary(db)
    return ApiResponse(data=data)


@router.get("/health/components", response_model=ApiResponse[list[HealthComponentData]])
def get_operations_health_components(
    component_type: str | None = None,
    status: HealthStatus | None = None,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[list[HealthComponentData]]:
    components = list_health_components(db, component_type=component_type, status=status)
    return ApiResponse(data=[_to_health_data(c) for c in components])


@router.post("/health/components", response_model=ApiResponse[HealthComponentData])
def record_operations_health_component(
    payload: HealthComponentRecordRequest,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[HealthComponentData]:
    component = record_component_health(
        db=db,
        component_key=payload.component_key,
        component_type=payload.component_type,
        name=payload.name,
        status=HealthStatus(payload.status),
        message=payload.message,
        metadata_json=payload.metadata_json,
    )
    return ApiResponse(data=_to_health_data(component))


# ==========================================
# ALERT ENDPOINTS
# ==========================================

@router.get("/alerts", response_model=ApiResponse[list[AlertData]])
def get_operations_alerts(
    alert_status: AlertStatus | None = Query(None, alias="status"),
    severity: AlertSeverity | None = None,
    source: str | None = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[list[AlertData]]:
    alerts, total = list_alerts(db, status=alert_status, severity=severity, source=source, limit=limit, offset=offset)
    return ApiResponse(data=[_to_alert_data(a) for a in alerts], meta={"total": total})


@router.post("/alerts", response_model=ApiResponse[AlertData], status_code=status.HTTP_201_CREATED)
def create_operations_alert(
    payload: AlertCreateRequest,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[AlertData]:
    alert, created = trigger_alert(
        db=db,
        source=payload.source,
        title=payload.title,
        severity=AlertSeverity(payload.severity),
        fingerprint=payload.fingerprint,
        message=payload.message,
        metadata_json=payload.metadata_json,
    )
    # If not created (deduplicated), return 200 OK explicitly or just the result. 
    # FastAPI will use 201 by default, which is fine for idempotency.
    return ApiResponse(data=_to_alert_data(alert))


@router.post("/alerts/{alert_id}/acknowledge", response_model=ApiResponse[AlertData])
def acknowledge_operations_alert(
    alert_id: int,
    payload: AlertAcknowledgeRequest,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[AlertData]:
    alert = acknowledge_alert(db, alert_id, current_admin, note=payload.note)
    return ApiResponse(data=_to_alert_data(alert))


@router.post("/alerts/{alert_id}/resolve", response_model=ApiResponse[AlertData])
def resolve_operations_alert(
    alert_id: int,
    payload: AlertResolveRequest,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[AlertData]:
    alert = resolve_alert(db, alert_id, current_admin, resolution_note=payload.resolution_note)
    return ApiResponse(data=_to_alert_data(alert))


# ==========================================
# INCIDENT ENDPOINTS
# ==========================================

@router.get("/incidents", response_model=ApiResponse[list[IncidentData]])
def get_operations_incidents(
    incident_status: IncidentStatus | None = Query(None, alias="status"),
    severity: IncidentSeverity | None = None,
    source: str | None = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[list[IncidentData]]:
    incidents, total = list_incidents(db, status=incident_status, severity=severity, source=source, limit=limit, offset=offset)
    return ApiResponse(data=[_to_incident_data(i) for i in incidents], meta={"total": total})


@router.post("/incidents", response_model=ApiResponse[IncidentData], status_code=status.HTTP_201_CREATED)
def create_operations_incident(
    payload: IncidentCreateRequest,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[IncidentData]:
    incident = create_incident(
        db=db,
        title=payload.title,
        source=payload.source,
        severity=IncidentSeverity(payload.severity),
        description=payload.description,
        alert_id=payload.alert_id,
        metadata_json=payload.metadata_json,
        admin_user=current_admin,
    )
    return ApiResponse(data=_to_incident_data(incident))


@router.post("/incidents/{incident_id}/acknowledge", response_model=ApiResponse[IncidentData])
def acknowledge_operations_incident(
    incident_id: int,
    payload: IncidentAcknowledgeRequest,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[IncidentData]:
    incident = acknowledge_incident(db, incident_id, current_admin, note=payload.note)
    return ApiResponse(data=_to_incident_data(incident))


@router.post("/incidents/{incident_id}/resolve", response_model=ApiResponse[IncidentData])
def resolve_operations_incident(
    incident_id: int,
    payload: IncidentResolveRequest,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[IncidentData]:
    incident = resolve_incident(db, incident_id, current_admin, resolution_note=payload.resolution_note)
    return ApiResponse(data=_to_incident_data(incident))


# ==========================================
# PHASE 2C MONITORING ENDPOINTS (read-only)
# ==========================================

@router.get("/queues", response_model=ApiResponse[list[dict]])
def get_operations_queues(
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[list[dict]]:
    """Queue health summary over EXISTING state machines (read-only).

    Triggers HealthComponent upsert + dedupe alerts for failures/staleness.
    Never mutates queue rows and never auto-retries anything.
    """
    from app.services.operational_monitoring_service import run_queue_health_check

    metrics = run_queue_health_check(db)
    return ApiResponse(data=[
        {
            "queue_key": m.queue_key,
            "classification": m.classification,
            **m.to_metadata(),
        }
        for m in metrics
    ])


@router.get("/system", response_model=ApiResponse[dict])
def get_operations_system(
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[dict]:
    """Disk/memory/process health (OPS-008). No environment or cmdline exposure."""
    from app.services.operational_monitoring_service import run_system_health_check

    metrics = run_system_health_check(
        db,
        disk_warning=settings.ops_disk_warning_percent,
        disk_critical=settings.ops_disk_critical_percent,
        memory_warning=settings.ops_memory_warning_percent,
        memory_critical=settings.ops_memory_critical_percent,
    )
    # Strip pid: internal runtime detail, not needed by consumers.
    if "process" in metrics:
        metrics["process"].pop("pid", None)
    return ApiResponse(data=metrics)


@router.get("/tls", response_model=ApiResponse[list[dict]])
def get_operations_tls(
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[list[dict]]:
    """TLS certificate expiry for CONFIGURED domains only (OPS-009).

    The allowlist comes from settings.ops_tls_domains; no arbitrary host input
    is accepted (SSRF-safe). Probes run synchronously; on failure the
    HealthComponent is degraded/unhealthy with a deduped alert.
    """
    from app.services.operational_monitoring_service import run_tls_health_check

    domains = [d.strip() for d in settings.ops_tls_domains.split(",") if d.strip()]
    if not domains:
        return ApiResponse(data=[])
    results = run_tls_health_check(
        db,
        domains,
        warning_days=settings.ops_tls_warning_days,
        critical_days=settings.ops_tls_critical_days,
        timeout_seconds=settings.ops_tls_timeout_seconds,
    )
    return ApiResponse(data=[r.to_metadata() | {"status": r.status} for r in results])


@router.get("/release", response_model=ApiResponse[dict])
def get_operations_release(
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_admin_or_owner),
) -> ApiResponse[dict]:
    """Release/version drift (OPS-010). Expected values come from env config;
    DB revision comes from alembic_version. No Git executable required."""
    from app.services.operational_monitoring_service import run_release_health_check

    health = run_release_health_check(db)
    return ApiResponse(data=health.to_metadata() | {"status": health.status})
