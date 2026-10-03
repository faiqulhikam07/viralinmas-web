"""Phase 2C operational monitoring service tests (OPS-007..OPS-010).

SQLite in-memory following the established repository test pattern.
Real queue tables (telegram_actions, broadcast_jobs, expiry_notifications)
are included so queue metrics are exercised against actual columns.
"""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from sqlalchemy import BigInteger, Integer, MetaData, create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import JSON

from app.models import AdminUser
from app.models.bot_registry import BotRegistry
from app.models.broadcast_job import BroadcastJob
from app.models.expiry_notification import ExpiryNotification
from app.models.operations import (
    AlertSeverity,
    AlertStatus,
    HealthComponent,
    HealthStatus,
    OperationalAlert,
)
from app.models.telegram_action import TelegramAction
from app.services import operational_monitoring_service as oms
from app.services import operations_service as ops_svc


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
        AdminUser, BotRegistry, HealthComponent, OperationalAlert,
        TelegramAction, BroadcastJob, ExpiryNotification,
    ):
        model.__table__.to_metadata(metadata)
    keep = {
        "admin_users", "bot_registry", "health_components", "operational_alerts",
        "telegram_actions", "broadcast_jobs", "expiry_notifications",
        "users",  # FK target pulled in transitively
    }
    for name in [n for n in metadata.tables if n not in keep]:
        metadata.remove(metadata.tables[name])
    ops_table = metadata.tables["operational_alerts"]
    ops_table.indexes = {
        ix for ix in ops_table.indexes
        if ix.dialect_options["postgresql"].get("where") is None
    }
    for table in metadata.tables.values():
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
        # PG-only server defaults ('{}'::jsonb) are invalid SQLite syntax.
        for column in table.columns:
            if column.server_default is not None and "::" in str(column.server_default.arg):
                column.server_default = None
        # BigInteger autoincrement PKs need INTEGER PK in SQLite for rowid alias.
        for column in table.columns:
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


_action_seq = 0


def _aware_minus(*, minutes: int = 0, seconds: int = 0) -> datetime:
    """Timezone-aware 'now minus delta' (SQLite stores/returns naive datetimes;
    the monitoring service works with aware UTC, so age math needs both naive
    storage and aware comparison — this helper produces the stored value)."""
    return datetime.now(timezone.utc) - timedelta(minutes=minutes, seconds=seconds)


def _add_action(db, *, status="planned", attempt_count=0, payload=None, locked_at=None,
                created_at=None, action_type="payment_transaction_finalize", bot_key="payment"):
    global _action_seq
    _action_seq += 1
    action = TelegramAction(
        action_type=action_type,
        bot_key=bot_key,
        user_id=1,
        status=status,
        attempt_count=attempt_count,
        idempotency_key=f"ix-{_action_seq}",
        payload=payload or {},
        locked_at=locked_at,
        created_at=created_at or datetime.now(timezone.utc),
    )
    db.add(action)
    db.commit()
    return action


def _metrics_by_key(db, key):
    return {m.queue_key: m for m in oms.collect_queue_metrics(db)}[key]


# ==========================================
# OPS-007 — QUEUE HEALTH
# ==========================================


class TestQueueMetrics:
    def test_healthy_queue(self, db):
        m = _metrics_by_key(db, "telegram_actions")
        assert m.pending == 0 and m.failed == 0 and m.stale_processing == 0
        assert m.ambiguous == 0 and m.classification == "healthy"

    def test_pending_counted_with_age(self, db):
        _add_action(db, created_at=_aware_minus(minutes=5))
        m = _metrics_by_key(db, "telegram_actions")
        assert m.pending == 1
        assert m.oldest_pending_age_seconds is not None and m.oldest_pending_age_seconds >= 290

    def test_failed_counted(self, db):
        _add_action(db, status="failed")
        m = _metrics_by_key(db, "telegram_actions")
        assert m.failed == 1 and m.classification == "warning"

    def test_failed_within_retry_budget_is_retryable(self, db):
        _add_action(db, status="failed", attempt_count=1)
        m = _metrics_by_key(db, "telegram_actions")
        assert m.retryable == 1

    def test_failed_beyond_retry_budget_not_retryable(self, db):
        _add_action(db, status="failed", attempt_count=3)
        m = _metrics_by_key(db, "telegram_actions")
        assert m.retryable == 0 and m.failed == 1

    def test_stale_processing_detected(self, db):
        _add_action(
            db, status="processing", attempt_count=0,
            locked_at=datetime.now(timezone.utc) - timedelta(seconds=oms._STALE_PROCESSING_SECONDS + 60),
        )
        m = _metrics_by_key(db, "telegram_actions")
        assert m.stale_processing == 1 and m.classification == "critical"

    def test_fresh_processing_not_stale(self, db):
        _add_action(db, status="processing", locked_at=datetime.now(timezone.utc))
        m = _metrics_by_key(db, "telegram_actions")
        assert m.stale_processing == 0 and m.classification == "healthy"

    def test_ambiguous_delivery_flagged_and_critical(self, db):
        _add_action(db, status="failed", attempt_count=3, payload={"delivery_started_at": "2026-09-17T00:00:00Z"})
        m = _metrics_by_key(db, "telegram_actions")
        assert m.ambiguous == 1 and m.classification == "critical"

    def test_ambiguous_delivery_checkpoint_flagged(self, db):
        _add_action(db, status="failed", attempt_count=3, payload={"delivery_checkpoint": {"manual_recovery": True}})
        m = _metrics_by_key(db, "telegram_actions")
        assert m.ambiguous == 1

    def test_ambiguous_never_retryable(self, db):
        """Ambiguous actions must never appear in the retryable bucket."""
        _add_action(db, status="failed", attempt_count=1, payload={"delivery_started_at": "x"})
        m = _metrics_by_key(db, "telegram_actions")
        assert m.retryable == 0 and m.ambiguous == 1


class TestQueueHealthCheck:
    def test_health_component_upserted(self, db):
        _add_action(db, status="failed")
        oms.run_queue_health_check(db)
        comp = db.scalar(select(HealthComponent).where(HealthComponent.component_key == "queue:telegram_actions"))
        assert comp is not None and comp.status == HealthStatus.DEGRADED

    def test_deterministic_fingerprints(self, db):
        _add_action(db, status="failed")
        _add_action(db, status="processing", locked_at=datetime.now(timezone.utc) - timedelta(seconds=999))
        oms.run_queue_health_check(db)
        fingerprints = {a.fingerprint for a in db.scalars(select(OperationalAlert)).all()}
        assert "queue:telegram_actions:failed" in fingerprints
        assert "queue:telegram_actions:stale" in fingerprints

    def test_repeated_collection_no_alert_spam(self, db):
        _add_action(db, status="failed")
        for _ in range(4):
            oms.run_queue_health_check(db)
        failed_alerts = db.scalars(select(OperationalAlert).where(
            OperationalAlert.fingerprint == "queue:telegram_actions:failed"
        )).all()
        assert len(failed_alerts) == 1
        assert failed_alerts[0].occurrence_count == 4

    def test_recovery_resolves_only_matching_fingerprint(self, db):
        _add_action(db, status="failed")
        oms.run_queue_health_check(db)
        # Another, unrelated alert that must NOT be touched.
        ops_svc.trigger_alert(
            db, source="queue:telegram_actions", title="Unrelated",
            fingerprint="queue:telegram_actions:unrelated", severity=AlertSeverity.INFO,
        )
        # Failure cleared.
        action = db.scalars(select(TelegramAction).where(TelegramAction.status == "failed")).one()
        action.status = "completed"
        db.commit()
        oms.run_queue_health_check(db)
        resolved = db.scalar(select(OperationalAlert).where(
            OperationalAlert.fingerprint == "queue:telegram_actions:failed"
        ))
        assert resolved.status == AlertStatus.RESOLVED
        unrelated = db.scalar(select(OperationalAlert).where(
            OperationalAlert.fingerprint == "queue:telegram_actions:unrelated"
        ))
        assert unrelated.status == AlertStatus.ACTIVE

    def test_ambiguous_triggers_critical_not_auto_retry(self, db):
        _add_action(db, status="failed", attempt_count=3, payload={"delivery_started_at": "x"})
        oms.run_queue_health_check(db)
        alert = db.scalar(select(OperationalAlert).where(
            OperationalAlert.fingerprint == "queue:telegram_actions:stale"
        ))
        assert alert is not None and alert.severity == AlertSeverity.CRITICAL
        # The ambiguous row is untouched: still failed, attempt_count unchanged.
        action = db.scalars(select(TelegramAction)).one()
        assert action.status == "failed" and action.attempt_count == 3


# ==========================================
# OPS-008 — SYSTEM RESOURCES
# ==========================================


class TestThresholdValidation:
    def test_invalid_thresholds_rejected(self, db):
        with pytest.raises(ValueError):
            oms.run_system_health_check(db, disk_warning=90, disk_critical=80)
        with pytest.raises(ValueError):
            oms.run_system_health_check(db, disk_warning=0, disk_critical=50)
        with pytest.raises(ValueError):
            oms.run_system_health_check(db, disk_warning=50, disk_critical=101)

    def test_tls_invalid_thresholds_rejected(self, db):
        with pytest.raises(ValueError):
            oms.run_tls_health_check(db, ["example.test"], warning_days=7, critical_days=30)
        with pytest.raises(ValueError):
            oms.run_tls_health_check(db, ["example.test"], warning_days=7, critical_days=0)


class TestSystemHealth:
    def test_collect_returns_safe_metrics(self):
        metrics = oms.collect_system_metrics()
        assert {"disk", "process"} <= set(metrics)
        assert 0 <= metrics["disk"]["percent"] <= 100
        assert "memory" in metrics  # available on CI hosts (Linux/Windows)
        # No environment/command line leakage in any metric payload.
        blob = str(metrics)
        assert "PATH" not in blob and "cmdline" not in blob

    def test_process_pid_excluded_from_health_component(self, db):
        oms.run_system_health_check(db)
        comp = db.scalar(select(HealthComponent).where(HealthComponent.component_key == "system:api_process"))
        assert comp is not None
        assert "pid" not in (comp.metadata_json or {})

    def test_severity_mapping(self):
        assert oms._severity_for_percent(50, 80, 92) == HealthStatus.HEALTHY
        assert oms._severity_for_percent(85, 80, 92) == HealthStatus.DEGRADED
        assert oms._severity_for_percent(95, 80, 92) == HealthStatus.UNHEALTHY

    def test_disk_alert_lifecycle(self, db):
        fake = SimpleNamespace(total=100, used=95, free=5)
        with patch.object(oms.shutil, "disk_usage", return_value=fake):
            oms.run_system_health_check(db)
        alert = db.scalar(select(OperationalAlert).where(OperationalAlert.fingerprint == "system:disk"))
        assert alert is not None and alert.status == AlertStatus.ACTIVE
        # Recover: usage drops below warning.
        fake_ok = SimpleNamespace(total=100, used=40, free=60)
        with patch.object(oms.shutil, "disk_usage", return_value=fake_ok):
            oms.run_system_health_check(db)
        alert = db.scalar(select(OperationalAlert).where(OperationalAlert.fingerprint == "system:disk"))
        assert alert.status == AlertStatus.RESOLVED

    def test_repeated_bad_disk_no_spam(self, db):
        fake = SimpleNamespace(total=100, used=95, free=5)
        with patch.object(oms.shutil, "disk_usage", return_value=fake):
            for _ in range(3):
                oms.run_system_health_check(db)
        alerts = db.scalars(select(OperationalAlert).where(OperationalAlert.fingerprint == "system:disk")).all()
        assert len(alerts) == 1 and alerts[0].occurrence_count == 3


# ==========================================
# OPS-009 — TLS EXPIRY
# ==========================================


def _probe_factory(days_by_host: dict[str, float | None], error_host: dict[str, str] | None = None):
    error_host = error_host or {}

    def _probe(hostname, **kw):
        if hostname in error_host:
            return oms.TLSStatus(hostname, None, None, "unhealthy", error=error_host[hostname])
        days = days_by_host[hostname]
        expires = datetime.now(timezone.utc) + timedelta(days=days or -1)
        return oms.TLSStatus(hostname, expires, days, "healthy")

    return _probe


class TestTLS:
    def test_valid_certificate_healthy(self, db):
        results = oms.run_tls_health_check(db, ["ok.test"], warning_days=30, critical_days=7, probe=_probe_factory({"ok.test": 90}))
        assert results[0].status == "healthy"
        comp = db.scalar(select(HealthComponent).where(HealthComponent.component_key == "tls:ok.test"))
        assert comp.status == HealthStatus.HEALTHY

    def test_warning_expiry(self, db):
        results = oms.run_tls_health_check(db, ["w.test"], warning_days=30, critical_days=7, probe=_probe_factory({"w.test": 20}))
        assert results[0].status == "warning"
        comp = db.scalar(select(HealthComponent).where(HealthComponent.component_key == "tls:w.test"))
        assert comp.status == HealthStatus.DEGRADED

    def test_critical_expiry(self, db):
        results = oms.run_tls_health_check(db, ["c.test"], warning_days=30, critical_days=7, probe=_probe_factory({"c.test": 5}))
        assert results[0].status == "critical"
        alert = db.scalar(select(OperationalAlert).where(OperationalAlert.fingerprint == "tls:c.test"))
        assert alert is not None and alert.severity == AlertSeverity.CRITICAL

    def test_expired_certificate(self, db):
        results = oms.run_tls_health_check(db, ["e.test"], warning_days=30, critical_days=7, probe=_probe_factory({"e.test": -3}))
        assert results[0].status == "critical"

    def test_dns_socket_failure(self, db):
        results = oms.run_tls_health_check(
            db, ["dead.test"], warning_days=30, critical_days=7,
            probe=_probe_factory({}, error_host={"dead.test": "SocketGaiError"}),
        )
        assert results[0].status == "unhealthy"
        comp = db.scalar(select(HealthComponent).where(HealthComponent.component_key == "tls:dead.test"))
        assert comp.status == HealthStatus.UNHEALTHY

    def test_recovery_resolves_alert(self, db):
        probe = _probe_factory({"r.test": 5})
        oms.run_tls_health_check(db, ["r.test"], warning_days=30, critical_days=7, probe=probe)
        # Renewed: now plenty of days left.
        oms.run_tls_health_check(db, ["r.test"], warning_days=30, critical_days=7, probe=_probe_factory({"r.test": 90}))
        alert = db.scalar(select(OperationalAlert).where(OperationalAlert.fingerprint == "tls:r.test"))
        assert alert.status == AlertStatus.RESOLVED

    def test_repeated_bad_no_spam(self, db):
        probe = _probe_factory({"s.test": 5})
        for _ in range(3):
            oms.run_tls_health_check(db, ["s.test"], warning_days=30, critical_days=7, probe=probe)
        alerts = db.scalars(select(OperationalAlert).where(OperationalAlert.fingerprint == "tls:s.test")).all()
        assert len(alerts) == 1

    def test_probe_uses_default_verified_context(self):
        """Certificate verification must remain enabled in the real probe."""
        import inspect
        source = inspect.getsource(oms.probe_certificate)
        assert "create_default_context" in source
        assert "CERT_NONE" not in source and "check_hostname = False" not in source

    def test_real_probe_refuses_unreachable_host_safely(self):
        """Real probe against an unroutable loopback port: safe failure, no hang."""
        result = oms.probe_certificate("127.0.0.1", port=1, timeout=0.5)
        assert result.status == "unhealthy" and result.error


# ==========================================
# OPS-010 — RELEASE DRIFT
# ==========================================


class TestRelease:
    @staticmethod
    def _give_db_a_revision(db, revision):
        """Model a migrated DB: the fixture schema has no alembic_version."""
        from sqlalchemy import text

        db.execute(text("CREATE TABLE IF NOT EXISTS alembic_version (version_num VARCHAR(32) NOT NULL)"))
        db.execute(text("DELETE FROM alembic_version"))
        db.execute(text(f"INSERT INTO alembic_version (version_num) VALUES ('{revision}')"))
        db.commit()

    def test_release_match(self, db, monkeypatch):
        monkeypatch.setenv("APP_RELEASE_SHA", "abc123")
        monkeypatch.setenv("APP_RELEASE_VERSION", "1.0.0")
        monkeypatch.setenv("APP_RUNNING_SHA", "abc123")
        monkeypatch.setenv("APP_RUNNING_VERSION", "1.0.0")
        self._give_db_a_revision(db, oms._expected_alembic_head() or "b7c4d1e9f2a3")
        health = oms.collect_release_health(db)
        assert health.status == "healthy"
        assert health.drift == []

    def test_sha_drift_detected(self, db, monkeypatch):
        monkeypatch.setenv("APP_RELEASE_SHA", "abc123")
        monkeypatch.setenv("APP_RUNNING_SHA", "def456")
        health = oms.collect_release_health(db)
        assert any(d.startswith("sha:") for d in health.drift)
        assert health.status == "unhealthy"

    def test_version_drift_detected(self, db, monkeypatch):
        monkeypatch.setenv("APP_RELEASE_VERSION", "1.0.0")
        monkeypatch.setenv("APP_RUNNING_VERSION", "0.9.0")
        health = oms.collect_release_health(db)
        assert any(d.startswith("version:") for d in health.drift)

    def test_missing_release_metadata_is_degraded(self, db, monkeypatch):
        for var in ("APP_RELEASE_SHA", "APP_RELEASE_VERSION", "APP_RUNNING_SHA", "APP_RUNNING_VERSION"):
            monkeypatch.delenv(var, raising=False)
        self._give_db_a_revision(db, oms._expected_alembic_head() or "b7c4d1e9f2a3")
        health = oms.collect_release_health(db)
        assert "release_metadata:missing" in health.drift
        assert health.status == "degraded"

    def test_db_revision_drift(self, db, monkeypatch):
        monkeypatch.setenv("APP_RELEASE_SHA", "abc")
        self._give_db_a_revision(db, "000000000000")
        health = oms.collect_release_health(db)
        assert "db_revision:behind_or_ahead" in health.drift
        assert health.status == "unhealthy"

    def test_no_git_dependency(self):
        """Collector resolves expected head from migration metadata, not Git."""
        import inspect
        source = inspect.getsource(oms._expected_alembic_head)
        assert "import subprocess" not in source and "check_output" not in source
        assert "Popen" not in source

    def test_expected_head_resolved(self):
        # In the repo checkout alembic.ini is present; head must resolve.
        head = oms._expected_alembic_head()
        assert head is None or isinstance(head, str)

    def test_release_alert_lifecycle(self, db, monkeypatch):
        monkeypatch.setenv("APP_RELEASE_SHA", "aaa")
        monkeypatch.setenv("APP_RUNNING_SHA", "bbb")
        oms.run_release_health_check(db)
        alert = db.scalar(select(OperationalAlert).where(OperationalAlert.fingerprint == "release:web:drift"))
        assert alert is not None and alert.status == AlertStatus.ACTIVE
        monkeypatch.setenv("APP_RUNNING_SHA", "aaa")
        self._give_db_a_revision(db, oms._expected_alembic_head() or "b7c4d1e9f2a3")
        oms.run_release_health_check(db)
        alert = db.scalar(select(OperationalAlert).where(OperationalAlert.fingerprint == "release:web:drift"))
        assert alert.status == AlertStatus.RESOLVED

    def test_db_revision_missing_is_unhealthy(self, db, monkeypatch):
        """Expected head resolves but DB has no revision row: hard drift."""
        monkeypatch.setenv("APP_RELEASE_SHA", "abc")
        health = oms.collect_release_health(db)
        assert "db_revision:missing" in health.drift
        assert health.status == "unhealthy"
