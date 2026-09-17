"""Phase 2A operations API tests (OPS-001/002/003).

Follows the repository API test pattern (see test_rejoin_pending_api.py):
SQLite in-memory, dependency overrides, Telegram/network booby-trapped.
"""

from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, Integer, JSON, MetaData, create_engine, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import AdminRole, AdminUser, AuditLog
from app.models.bot_registry import BotRegistry
from app.models.operations import (
    HealthComponent, OperationalAlert, OperationalIncident,
)
from app.services.telegram_api_client import TelegramApiClient


OWNER_ID = 950
ADMIN_ID = 951


KEEP_TABLES = {
    "admin_users", "audit_logs", "bot_registry",
    "health_components", "operational_alerts", "operational_incidents",
}


def _create_test_env(monkeypatch):
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in (AdminUser, AuditLog, BotRegistry, HealthComponent, OperationalAlert, OperationalIncident):
        model.__table__.to_metadata(metadata)
    for name in [n for n in metadata.tables if n not in KEEP_TABLES]:
        metadata.remove(metadata.tables[name])
    for table in metadata.tables.values():
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
            if column.primary_key and isinstance(column.type, BigInteger):
                column.type = Integer()
    # PG-only partial unique index: SQLite would emulate it as a FULL unique
    # index and block resolve-then-retrigger; real behavior proven on PG.
    ops_table = metadata.tables["operational_alerts"]
    ops_table.indexes = {
        ix for ix in ops_table.indexes
        if ix.dialect_options["postgresql"].get("where") is None
    }
    metadata.create_all(engine)

    monkeypatch.setattr(
        TelegramApiClient, "_request",
        Mock(side_effect=AssertionError("Telegram calls forbidden in operations API tests")),
    )
    monkeypatch.setattr(
        httpx.HTTPTransport, "handle_request",
        Mock(side_effect=AssertionError("HTTP network forbidden")),
    )

    previous_overrides = app.dependency_overrides.copy()
    db = Session(engine, expire_on_commit=False)
    owner = AdminUser(
        id=OWNER_ID, username="ops-owner", password_hash="fake",
        role=AdminRole.OWNER, is_active=True,
    )
    admin = AdminUser(
        id=ADMIN_ID, username="ops-admin", password_hash="fake",
        role=AdminRole.ADMIN, is_active=True,
    )
    db.add_all([owner, admin])
    db.commit()

    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_admin] = lambda: owner
    client = TestClient(app)

    def cleanup():
        db.close()
        app.dependency_overrides = previous_overrides

    return client, db, owner, admin, cleanup


def _count(db, model):
    return int(db.scalar(select(func.count()).select_from(model)) or 0)


# ==========================================
# RBAC
# ==========================================


def test_read_endpoints_allow_admin(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        app.dependency_overrides[get_current_admin] = lambda: admin
        response = client.get("/api/v1/operations/health/components")
        assert response.status_code == 200
        assert response.json()["success"] is True
        response = client.get("/api/v1/operations/alerts")
        assert response.status_code == 200
    finally:
        cleanup()


def test_mutation_endpoints_reject_admin(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        app.dependency_overrides[get_current_admin] = lambda: admin
        for method, url, json in [
            ("post", "/api/v1/operations/health/components", {"component_key": "x", "component_type": "api", "status": "healthy"}),
            ("post", "/api/v1/operations/alerts", {"source": "x", "title": "t", "severity": "INFO"}),
            ("post", "/api/v1/operations/incidents", {"title": "t", "source": "x", "severity": "WARNING"}),
            ("post", "/api/v1/operations/incidents/1/acknowledge", {}),
            ("post", "/api/v1/operations/incidents/1/resolve", {"resolution_note": "n"}),
            ("post", "/api/v1/operations/alerts/1/acknowledge", {}),
            ("post", "/api/v1/operations/alerts/1/resolve", {"resolution_note": "n"}),
        ]:
            response = getattr(client, method)(url, json=json)
            assert response.status_code == 403, f"{method} {url} -> {response.status_code}"
    finally:
        cleanup()


# ==========================================
# HEALTH API
# ==========================================


def test_health_components_empty_list(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        response = client.get("/api/v1/operations/health/components")
        assert response.status_code == 200
        assert response.json()["data"] == []
    finally:
        cleanup()


def test_record_health_component_owner(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        response = client.post(
            "/api/v1/operations/health/components",
            json={"component_key": "api:main", "component_type": "api", "status": "healthy", "message": "ok"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        assert body["data"]["component_key"] == "api:main"
        assert body["data"]["status"] == "healthy"
        assert _count(db, HealthComponent) == 1
    finally:
        cleanup()


def test_record_health_component_invalid_status_rejected(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        response = client.post(
            "/api/v1/operations/health/components",
            json={"component_key": "api:main", "component_type": "api", "status": "flaky"},
        )
        assert response.status_code == 422
    finally:
        cleanup()


def test_health_component_type_filter(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        db.add_all([
            HealthComponent(component_key="api:main", component_type="api", name="API", status="healthy"),
            HealthComponent(component_key="bot:payment", component_type="bot", name="Bot", status="healthy"),
        ])
        db.commit()
        response = client.get("/api/v1/operations/health/components", params={"component_type": "bot"})
        assert response.status_code == 200
        data = response.json()["data"]
        assert len(data) == 1
        assert data[0]["component_key"] == "bot:payment"
    finally:
        cleanup()


def test_health_summary_endpoint(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        response = client.get("/api/v1/operations/health/summary")
        assert response.status_code == 200
        body = response.json()["data"]
        assert body["overall_status"] in {"healthy", "degraded", "unhealthy", "unknown"}
        assert body["total_components"] >= 1  # database:primary check always runs
        assert "active_alerts_count" in body
        assert "open_incidents_count" in body
    finally:
        cleanup()


# ==========================================
# ALERT API
# ==========================================


def _seed_alert(db, source="api", fingerprint="fp-1", title="High latency", status="ACTIVE"):
    alert = OperationalAlert(
        source=source, fingerprint=fingerprint, title=title,
        severity="WARNING", status=status, occurrence_count=1,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


def test_alert_list_filter_and_pagination(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_alert(db, source="api", fingerprint="fp-1")
        _seed_alert(db, source="disk", fingerprint="fp-2", title="Disk 90%")
        _seed_alert(db, source="api", fingerprint="fp-3", title="Old", status="RESOLVED")

        response = client.get("/api/v1/operations/alerts")
        assert response.status_code == 200
        assert response.json()["meta"]["total"] == 3

        response = client.get("/api/v1/operations/alerts", params={"source": "api"})
        assert response.json()["meta"]["total"] == 2

        response = client.get("/api/v1/operations/alerts", params={"status": "active", "limit": 1, "offset": 1})
        body = response.json()
        assert body["meta"]["total"] == 2
        assert len(body["data"]) == 1
    finally:
        cleanup()


def test_alert_create_and_dedupe_via_api(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        payload = {"source": "queue", "title": "Backlog", "severity": "WARNING", "fingerprint": "queue_backlog"}
        r1 = client.post("/api/v1/operations/alerts", json=payload)
        assert r1.status_code == 201
        r2 = client.post("/api/v1/operations/alerts", json=payload)
        # Route declares 201 for both create and dedupe-hit paths.
        assert r2.status_code == 201
        assert _count(db, OperationalAlert) == 1
        alert = db.scalar(select(OperationalAlert))
        assert alert.occurrence_count == 2
    finally:
        cleanup()


def test_alert_acknowledge_owner_and_audit(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        alert = _seed_alert(db)
        response = client.post(f"/api/v1/operations/alerts/{alert.id}/acknowledge", json={"note": "on it"})
        assert response.status_code == 200
        assert response.json()["data"]["status"] == "acknowledged"
        db.expire_all()
        audits = db.scalars(select(AuditLog).where(AuditLog.action == "operations.alert.acknowledge")).all()
        assert len(audits) == 1
    finally:
        cleanup()


def test_alert_resolve_and_retrigger_fresh_alert(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        alert = _seed_alert(db)
        response = client.post(
            f"/api/v1/operations/alerts/{alert.id}/resolve",
            json={"resolution_note": "fixed"},
        )
        assert response.status_code == 200
        assert response.json()["data"]["status"] == "resolved"

        # Retrigger creates a fresh active alert (partial index behavior).
        r2 = client.post(
            "/api/v1/operations/alerts",
            json={"source": "api", "title": "High latency", "severity": "WARNING", "fingerprint": "fp-1"},
        )
        assert r2.status_code == 201
        assert _count(db, OperationalAlert) == 2
    finally:
        cleanup()


def test_alert_resolve_already_resolved_idempotent(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        alert = _seed_alert(db, status="RESOLVED")
        response = client.post(
            f"/api/v1/operations/alerts/{alert.id}/resolve",
            json={"resolution_note": "again"},
        )
        assert response.status_code == 200
        # No second resolve audit was written.
        audits = db.scalars(select(AuditLog).where(AuditLog.action == "operations.alert.resolve")).all()
        assert len(audits) == 0
    finally:
        cleanup()


def test_alert_acknowledge_missing_404(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        response = client.post("/api/v1/operations/alerts/9999/acknowledge", json={})
        assert response.status_code == 404
    finally:
        cleanup()


# ==========================================
# INCIDENT API
# ==========================================


def _seed_incident(db, title="DB down", status="OPEN"):
    number = f"INC-20260917-{_count(db, OperationalIncident) + 1:04d}"
    incident = OperationalIncident(
        incident_number=number, title=title, severity="CRITICAL",
        status=status, source="ops",
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)
    return incident


def test_incident_list_filter(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_incident(db, title="a")
        _seed_incident(db, title="b", status="RESOLVED")
        response = client.get("/api/v1/operations/incidents", params={"status": "open"})
        assert response.status_code == 200
        body = response.json()
        assert body["meta"]["total"] == 1
        assert body["data"][0]["title"] == "a"
    finally:
        cleanup()


def test_incident_create_owner_audited(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        response = client.post(
            "/api/v1/operations/incidents",
            json={"title": "Queue stalled", "source": "queue", "severity": "CRITICAL"},
        )
        assert response.status_code == 201
        body = response.json()
        assert body["data"]["status"] == "open"
        assert body["data"]["incident_number"].startswith("INC-")
        audits = db.scalars(select(AuditLog).where(AuditLog.action == "operations.incident.create")).all()
        assert len(audits) == 1
    finally:
        cleanup()


def test_incident_acknowledge_then_resolve_lifecycle(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        incident = _seed_incident(db)
        r1 = client.post(f"/api/v1/operations/incidents/{incident.id}/acknowledge", json={"note": "looking"})
        assert r1.status_code == 200
        assert r1.json()["data"]["status"] == "acknowledged"
        r2 = client.post(f"/api/v1/operations/incidents/{incident.id}/resolve", json={"resolution_note": "mitigated"})
        assert r2.status_code == 200
        assert r2.json()["data"]["status"] == "resolved"
        # acknowledge after resolve must be rejected (no reopen contract)
        r3 = client.post(f"/api/v1/operations/incidents/{incident.id}/acknowledge", json={})
        assert r3.status_code == 400
    finally:
        cleanup()


def test_incident_resolve_missing_404(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        response = client.post("/api/v1/operations/incidents/9999/resolve", json={"resolution_note": "x"})
        assert response.status_code == 404
    finally:
        cleanup()


def test_incident_link_alert_404_when_missing(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        response = client.post(
            "/api/v1/operations/incidents",
            json={"title": "x", "source": "ops", "severity": "WARNING", "alert_id": 4242},
        )
        assert response.status_code == 404
    finally:
        cleanup()
