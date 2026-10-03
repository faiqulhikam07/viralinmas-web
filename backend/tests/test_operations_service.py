"""Phase 2A operations foundation service tests (OPS-001/002/003).

SQLite in-memory via StaticPool, following the repository's established
test pattern (see test_rejoin_pending_service.py / test_rejoin_pending_api.py).
"""

from datetime import datetime, timezone

import pytest
from sqlalchemy import BigInteger, Integer, MetaData, create_engine, select, func
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import JSON

from app.models import AdminRole, AdminUser, AuditLog
from app.models.bot_registry import BotRegistry, BotStatus, BotType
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
from app.services import operations_service as svc


def _engine():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    # Build an isolated MetaData copy. Reusing the shared BotRegistry/Base
    # metadata here would permanently drop every non-operational table from the
    # global model registry for the rest of the pytest session, breaking later
    # suites that derive their own schema from the production models.
    metadata = MetaData()
    for model in (
        AdminUser, AuditLog, BotRegistry,
        HealthComponent, OperationalAlert, OperationalIncident,
    ):
        # to_metadata() also copies FK-referenced tables (e.g. telegram_actions
        # pulled in via audit_logs) so the schema stays referentially intact.
        model.__table__.to_metadata(metadata)
    # to_metadata() copies FK-referenced tables transitively (audit_logs pulls
    # telegram_actions, admin_users pulls support-ticket tables, etc.). Those
    # carry PG-only DDL ('::jsonb' server defaults, multi-line CHECK) that
    # SQLite cannot execute. Keep only the tables these tests touch and drop
    # the rest — SQLite does not enforce FK targets by default anyway.
    keep = {
        "admin_users", "audit_logs", "bot_registry",
        "health_components", "operational_alerts", "operational_incidents",
    }
    for name in [n for n in metadata.tables if n not in keep]:
        metadata.remove(metadata.tables[name])
    # The partial unique index on operational_alerts is PG-only
    # (postgresql_where); SQLite would emulate it as a FULL unique index and
    # wrongly block resolve-then-retrigger. Drop it from the SQLite copy —
    # its real behavior is proven by the dedicated PostgreSQL suite.
    ops_table = metadata.tables["operational_alerts"]
    ops_table.indexes = {
        ix for ix in ops_table.indexes
        if ix.dialect_options["postgresql"].get("where") is None
    }
    for table in metadata.tables.values():
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
            if column.primary_key and isinstance(column.type, BigInteger):
                column.type = Integer()
    metadata.create_all(engine)
    return engine


@pytest.fixture()
def db():
    engine = _engine()
    session = Session(engine, expire_on_commit=False)
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def _owner(db):
    user = AdminUser(
        id=7, username="ops-owner", password_hash="x",
        role=AdminRole.OWNER, is_active=True,
    )
    db.add(user)
    db.commit()
    return user


# ==========================================
# OPS-001 HEALTH
# ==========================================


class TestHealthComponent:
    def test_create_first_observation(self, db):
        component = svc.record_component_health(
            db, "api:main", "api",
            status=HealthStatus.HEALTHY,
            message="ok",
        )
        assert component.id is not None
        assert component.status == HealthStatus.HEALTHY
        assert component.last_checked_at is not None
        assert component.last_seen_at is not None
        assert component.consecutive_failures == 0
        # No alerts should exist for a healthy component.
        assert db.scalar(select(func.count()).select_from(OperationalAlert)) == 0

    def test_status_change_updates_status_changed_at(self, db):
        c = svc.record_component_health(db, "api:main", "api", status=HealthStatus.HEALTHY)
        first_change = c.status_changed_at

        c2 = svc.record_component_health(db, "api:main", "api", status=HealthStatus.UNHEALTHY, message="down")
        assert c2.status == HealthStatus.UNHEALTHY
        assert c2.status_changed_at is not None
        assert c2.status_changed_at != first_change or first_change is None
        assert c2.consecutive_failures == 1

    def test_same_status_keeps_status_changed_at(self, db):
        c1 = svc.record_component_health(db, "q:worker", "queue", status=HealthStatus.DEGRADED)
        changed_at = c1.status_changed_at
        c2 = svc.record_component_health(db, "q:worker", "queue", status=HealthStatus.DEGRADED)
        assert c2.status_changed_at == changed_at
        assert c2.consecutive_failures == 2

    def test_recovery_resets_failures_and_updates_last_seen(self, db):
        svc.record_component_health(db, "bot:x", "bot", status=HealthStatus.UNHEALTHY)
        c = svc.record_component_health(db, "bot:x", "bot", status=HealthStatus.HEALTHY)
        assert c.consecutive_failures == 0
        assert c.last_seen_at is not None

    def test_one_row_per_component_key(self, db):
        for _ in range(5):
            svc.record_component_health(db, "api:main", "api", status=HealthStatus.HEALTHY)
        rows = db.scalars(
            select(HealthComponent).where(HealthComponent.component_key == "api:main")
        ).all()
        assert len(rows) == 1

    def test_unhealthy_triggers_critical_alert_with_dedupe(self, db):
        svc.record_component_health(db, "bot:payment", "bot", status=HealthStatus.UNHEALTHY, message="no heartbeat")
        alerts = db.scalars(select(OperationalAlert)).all()
        assert len(alerts) == 1
        assert alerts[0].severity == AlertSeverity.CRITICAL
        assert alerts[0].fingerprint == "health_bot:payment_unhealthy"

        # Repeated unhealthy reports MUST NOT create alert spam.
        for _ in range(3):
            svc.record_component_health(db, "bot:payment", "bot", status=HealthStatus.UNHEALTHY, message="no heartbeat")
        alerts = db.scalars(select(OperationalAlert)).all()
        assert len(alerts) == 1
        assert alerts[0].occurrence_count == 4

    def test_recovery_auto_resolves_health_alert(self, db):
        svc.record_component_health(db, "bot:payment", "bot", status=HealthStatus.UNHEALTHY)
        c = svc.record_component_health(db, "bot:payment", "bot", status=HealthStatus.HEALTHY)
        alert = db.scalar(select(OperationalAlert))
        assert alert is not None
        assert alert.status == AlertStatus.RESOLVED
        assert alert.resolved_at is not None
        assert c.status == HealthStatus.HEALTHY

    def test_degraded_triggers_warning_alert(self, db):
        svc.record_component_health(db, "api:main", "api", status=HealthStatus.DEGRADED)
        alert = db.scalar(select(OperationalAlert))
        assert alert is not None
        assert alert.severity == AlertSeverity.WARNING


class TestBotHeartbeatIntegration:
    def _bot(self, db):
        bot = BotRegistry(
            bot_key="payment", name="Payment Bot",
            bot_type=BotType.PAYMENT, status=BotStatus.ONLINE,
            last_seen_at=datetime.now(timezone.utc),
            is_active=True,
        )
        db.add(bot)
        db.commit()
        return bot

    def test_heartbeat_maps_to_health(self, db):
        bot = self._bot(db)
        from app.services.bot_registry_service import effective_bot_status
        component = svc.record_bot_heartbeat_health(db, bot, effective_bot_status(bot))
        assert component.component_key == "bot:payment"
        assert component.component_type == "bot"
        assert component.status == HealthStatus.HEALTHY
        assert component.metadata_json["bot_key"] == "payment"

    def test_heartbeat_offline_maps_unhealthy(self, db):
        bot = self._bot(db)
        component = svc.record_bot_heartbeat_health(db, bot, BotStatus.OFFLINE)
        assert component.status == HealthStatus.UNHEALTHY
        # And the health-alert coupling produced a critical alert.
        alert = db.scalar(select(OperationalAlert))
        assert alert is not None
        assert alert.severity == AlertSeverity.CRITICAL


# ==========================================
# OPS-002 ALERT
# ==========================================


class TestAlertDedupe:
    def test_first_trigger_creates(self, db):
        alert, created = svc.trigger_alert(
            db, source="queue:worker", title="Queue backlog",
            severity=AlertSeverity.WARNING, fingerprint="queue_backlog",
        )
        assert created is True
        assert alert.status == AlertStatus.ACTIVE
        assert alert.occurrence_count == 1

    def test_repeated_occurrence_does_not_spam_rows(self, db):
        for _ in range(10):
            svc.trigger_alert(
                db, source="queue:worker", title="Queue backlog",
                severity=AlertSeverity.WARNING, fingerprint="queue_backlog",
            )
        rows = db.scalars(
            select(OperationalAlert).where(
                OperationalAlert.source == "queue:worker",
                OperationalAlert.fingerprint == "queue_backlog",
            )
        ).all()
        assert len(rows) == 1
        assert rows[0].occurrence_count == 10
        assert rows[0].status == AlertStatus.ACTIVE

    def test_same_condition_without_explicit_fingerprint_dedupes(self, db):
        svc.trigger_alert(db, source="api", title="High latency")
        alert2, created = svc.trigger_alert(db, source="api", title="High latency")
        assert created is False
        assert db.scalar(select(func.count()).select_from(OperationalAlert)) == 1

    def test_escalation_upgrades_severity(self, db):
        svc.trigger_alert(db, source="api", title="High latency", severity=AlertSeverity.INFO)
        alert, _ = svc.trigger_alert(db, source="api", title="High latency", severity=AlertSeverity.CRITICAL)
        assert alert.severity == AlertSeverity.CRITICAL

    def test_no_downgrade_of_severity(self, db):
        svc.trigger_alert(db, source="api", title="High latency", severity=AlertSeverity.CRITICAL)
        alert, _ = svc.trigger_alert(db, source="api", title="High latency", severity=AlertSeverity.INFO)
        assert alert.severity == AlertSeverity.CRITICAL

    def test_resolve_then_retrigger_creates_fresh_alert(self, db):
        owner = _owner(db)
        alert1, _ = svc.trigger_alert(db, source="disk", title="Disk 90%", severity=AlertSeverity.CRITICAL, fingerprint="disk_90")
        svc.resolve_alert(db, alert1.id, owner, resolution_note="cleaned logs")
        alert2, created = svc.trigger_alert(db, source="disk", title="Disk 90%", severity=AlertSeverity.CRITICAL, fingerprint="disk_90")
        assert created is True
        assert alert2.id != alert1.id
        assert db.scalar(select(func.count()).select_from(OperationalAlert)) == 2

    def test_severity_validation_rejects_unknown(self, db):
        from pydantic import ValidationError
        from app.schemas.operations import AlertCreateRequest
        with pytest.raises(ValidationError):
            AlertCreateRequest(source="api", title="x", severity="FATAL")


class TestAlertLifecycle:
    def test_acknowledge_is_idempotent(self, db):
        owner = _owner(db)
        alert, _ = svc.trigger_alert(db, source="api", title="latency")
        a1 = svc.acknowledge_alert(db, alert.id, owner, note="looking")
        a2 = svc.acknowledge_alert(db, alert.id, owner, note="still looking")
        assert a1.status == AlertStatus.ACKNOWLEDGED
        assert a2.status == AlertStatus.ACKNOWLEDGED
        # Duplicate acknowledgement must NOT create a second audit row.
        acks = db.scalars(
            select(AuditLog).where(AuditLog.action == "operations.alert.acknowledge")
        ).all()
        assert len(acks) == 1

    def test_acknowledge_resolved_alert_rejected(self, db):
        owner = _owner(db)
        alert, _ = svc.trigger_alert(db, source="api", title="latency")
        svc.resolve_alert(db, alert.id, owner, resolution_note="done")
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc:
            svc.acknowledge_alert(db, alert.id, owner)
        assert exc.value.status_code == 400

    def test_resolve_is_idempotent(self, db):
        owner = _owner(db)
        alert, _ = svc.trigger_alert(db, source="api", title="latency")
        r1 = svc.resolve_alert(db, alert.id, owner, resolution_note="fixed")
        r2 = svc.resolve_alert(db, alert.id, owner, resolution_note="fixed again")
        assert r1.status == AlertStatus.RESOLVED
        assert r2.status == AlertStatus.RESOLVED
        audits = db.scalars(
            select(AuditLog).where(AuditLog.action == "operations.alert.resolve")
        ).all()
        assert len(audits) == 1

    def test_mutations_are_audited(self, db):
        owner = _owner(db)
        alert, _ = svc.trigger_alert(db, source="api", title="latency")
        svc.acknowledge_alert(db, alert.id, owner, note="n1")
        svc.resolve_alert(db, alert.id, owner, resolution_note="n2")
        actions = {
            row.action
            for row in db.scalars(select(AuditLog)).all()
        }
        assert "operations.alert.acknowledge" in actions
        assert "operations.alert.resolve" in actions

    def test_missing_alert_404(self, db):
        owner = _owner(db)
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc:
            svc.acknowledge_alert(db, 9999, owner)
        assert exc.value.status_code == 404


# ==========================================
# OPS-003 INCIDENT
# ==========================================


class TestIncidentLifecycle:
    def test_create_open_incident(self, db):
        owner = _owner(db)
        inc = svc.create_incident(
            db, title="DB primary down", source="ops",
            severity=IncidentSeverity.CRITICAL, admin_user=owner,
        )
        assert inc.status == IncidentStatus.OPEN
        assert inc.incident_number.startswith("INC-")
        assert inc.opened_at is not None

    def test_incident_number_unique_within_day(self, db):
        owner = _owner(db)
        inc1 = svc.create_incident(db, title="a", source="ops", admin_user=owner)
        inc2 = svc.create_incident(db, title="b", source="ops", admin_user=owner)
        assert inc1.incident_number != inc2.incident_number

    def test_acknowledge_idempotent(self, db):
        owner = _owner(db)
        inc = svc.create_incident(db, title="x", source="ops", admin_user=owner)
        a1 = svc.acknowledge_incident(db, inc.id, owner)
        a2 = svc.acknowledge_incident(db, inc.id, owner)
        assert a1.status == IncidentStatus.ACKNOWLEDGED
        assert a2.status == IncidentStatus.ACKNOWLEDGED
        audits = db.scalars(
            select(AuditLog).where(AuditLog.action == "operations.incident.acknowledge")
        ).all()
        assert len(audits) == 1

    def test_acknowledge_resolved_rejected(self, db):
        owner = _owner(db)
        inc = svc.create_incident(db, title="x", source="ops", admin_user=owner)
        svc.resolve_incident(db, inc.id, owner, resolution_note="done")
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc:
            svc.acknowledge_incident(db, inc.id, owner)
        assert exc.value.status_code == 400

    def test_direct_open_to_resolved_is_supported(self, db):
        """Contract supports OPEN -> RESOLVED without prior acknowledgement."""
        owner = _owner(db)
        inc = svc.create_incident(db, title="x", source="ops", admin_user=owner)
        resolved = svc.resolve_incident(db, inc.id, owner, resolution_note="fixed instantly")
        assert resolved.status == IncidentStatus.RESOLVED
        assert resolved.acknowledged_at is None  # never acknowledged
        assert resolved.resolved_at is not None

    def test_resolve_and_stay_resolved(self, db):
        owner = _owner(db)
        inc = svc.create_incident(db, title="x", source="ops", admin_user=owner)
        resolved = svc.resolve_incident(db, inc.id, owner, resolution_note="mitigated")
        assert resolved.status == IncidentStatus.RESOLVED
        assert resolved.resolved_at is not None
        assert resolved.resolved_by_id == owner.id
        assert resolved.resolution_note == "mitigated"

    def test_invalid_transition_reopen_rejected(self, db):
        """No reopen contract exists: resolved must stay resolved server-side."""
        owner = _owner(db)
        inc = svc.create_incident(db, title="x", source="ops", admin_user=owner)
        svc.resolve_incident(db, inc.id, owner, resolution_note="done")
        # acknowledge after resolve is rejected
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            svc.acknowledge_incident(db, inc.id, owner)
        # resolve is idempotent: it can never move back to open/acknowledged
        again = svc.resolve_incident(db, inc.id, owner, resolution_note="done again")
        assert again.status == IncidentStatus.RESOLVED

    def test_alert_link_validated(self, db):
        owner = _owner(db)
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc:
            svc.create_incident(db, title="x", source="ops", alert_id=4242, admin_user=owner)
        assert exc.value.status_code == 404

    def test_link_to_alert(self, db):
        owner = _owner(db)
        alert, _ = svc.trigger_alert(db, source="disk", title="disk full", fingerprint="disk_full")
        inc = svc.create_incident(db, title="disk full incident", source="disk", alert_id=alert.id, admin_user=owner)
        assert inc.alert_id == alert.id

    def test_create_audited(self, db):
        owner = _owner(db)
        svc.create_incident(db, title="x", source="ops", admin_user=owner)
        audits = db.scalars(
            select(AuditLog).where(AuditLog.action == "operations.incident.create")
        ).all()
        assert len(audits) == 1

    def test_create_without_actor_skips_audit(self, db):
        """Automated/system creation has no admin_user: no audit row, still valid."""
        inc = svc.create_incident(db, title="auto", source="system")
        assert inc.status == IncidentStatus.OPEN
        assert db.scalar(select(func.count()).select_from(AuditLog)) == 0


class TestHealthSummary:
    def test_summary_counts(self, db):
        _owner(db)
        svc.record_component_health(db, "api:main", "api", status=HealthStatus.HEALTHY)
        svc.record_component_health(db, "bot:payment", "bot", status=HealthStatus.UNHEALTHY)
        svc.record_component_health(db, "queue:worker", "queue", status=HealthStatus.DEGRADED)
        summary = svc.get_health_summary(db)
        # get_health_summary syncs live sources: it re-checks the database
        # component itself (SELECT 1 -> healthy), on top of the three recorded
        # components.
        assert summary.total_components == 4
        assert summary.healthy_count == 2
        assert summary.unhealthy_count == 1
        assert summary.degraded_count == 1
        assert summary.overall_status == "unhealthy"
        # unhealthy + degraded components raised alerts
        assert summary.active_alerts_count >= 2

    def test_summary_overall_healthy(self, db):
        svc.record_component_health(db, "api:main", "api", status=HealthStatus.HEALTHY)
        summary = svc.get_health_summary(db)
        assert summary.overall_status == "healthy"
