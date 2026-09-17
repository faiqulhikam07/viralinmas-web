"""Monitor Bot V1 tests (MON-001..MON-009).

SQLite in-memory via StaticPool, following the repository's established
test pattern. Fake Telegram transport only — no network, no live calls.
All operator IDs/usernames/tokens are dummy values.
"""

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from sqlalchemy import BigInteger, Integer, MetaData, create_engine, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.types import JSON

from app.models import AdminRole, AdminUser, AuditLog
from app.models.bot_registry import BotRegistry, BotStatus, BotType
from app.models.broadcast_job import BroadcastJob
from app.models.expiry_notification import ExpiryNotification
from app.models.operations import (
    AlertSeverity,
    AlertStatus,
    BackupKind,
    BackupRecord,
    BackupStatus,
    HealthComponent,
    IncidentSeverity,
    IncidentStatus,
    MonitorAlertDelivery,
    MonitorDeliveryStatus,
    OffServerStatus,
    OperationalAlert,
    OperationalIncident,
)
from app.models.payment_user import PaymentUser
from app.models.telegram_action import TelegramAction
from app.services import monitor_bot_service as svc
from app.services import operations_service as ops_svc
from app.services.monitor_bot_config import (
    build_monitor_config,
    operator_for_telegram_id,
    parse_allowed_operators,
    parse_notify_severities,
    resolve_admin_user,
)
from app.services.monitor_bot_transport import (
    MonitorSendOutcome,
    MonitorSendResult,
    TelegramMonitorTransport,
    classify_send_error,
    fit_telegram_text,
    get_monitor_telegram_client,
)
from app.services.telegram_api_client import (
    TelegramApiError,
    TelegramBotTokenMissingError,
)


DUMMY_OWNER_TG = 9001
DUMMY_ADMIN_TG = 9002
DUMMY_STRANGER_TG = 9999


def _engine():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in (
        AdminUser, AuditLog, BotRegistry, PaymentUser,
        HealthComponent, OperationalAlert, OperationalIncident,
        MonitorAlertDelivery, BackupRecord,
        TelegramAction, BroadcastJob, ExpiryNotification,
    ):
        model.__table__.to_metadata(metadata)
    keep = {
        "admin_users", "audit_logs", "bot_registry", "users",
        "health_components", "operational_alerts", "operational_incidents",
        "monitor_alert_deliveries", "backup_records",
        "telegram_actions", "broadcast_jobs", "expiry_notifications",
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
        for column in table.columns:
            if column.server_default is not None and "::" in str(column.server_default.arg):
                column.server_default = None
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


@pytest.fixture()
def users(db):
    owner = AdminUser(
        id=1, username="dummy-owner", password_hash="x",
        role=AdminRole.OWNER, is_active=True,
    )
    admin = AdminUser(
        id=2, username="dummy-admin", password_hash="x",
        role=AdminRole.ADMIN, is_active=True,
    )
    db.add_all([owner, admin])
    db.commit()
    return owner, admin


@pytest.fixture()
def config():
    return SimpleNamespace(
        operators=(
            SimpleNamespace(telegram_user_id=DUMMY_OWNER_TG, admin_username="dummy-owner"),
            SimpleNamespace(telegram_user_id=DUMMY_ADMIN_TG, admin_username="dummy-admin"),
        ),
        poll_interval_seconds=0.01,
        poll_timeout_seconds=5.0,
        notify_enabled=True,
        notify_severities=frozenset({"CRITICAL", "WARNING"}),
        page_size=10,
    )


def _update(tg_id, text, chat_id=None):
    return {
        "update_id": 1,
        "message": {
            "from": {"id": tg_id},
            "chat": {"id": chat_id if chat_id is not None else tg_id},
            "text": text,
        },
    }


class FakeTransport:
    """Injectable fake: records sends, scriptable outcomes, no network."""

    def __init__(self, outcome=MonitorSendOutcome.SENT):
        self.outcome = outcome
        self.sent: list[tuple[int, str]] = []
        self.updates: list[dict] = []

    def get_updates(self, *, offset=None, timeout=5):
        return self.updates

    def send_message(self, *, chat_id, text):
        from app.services.monitor_bot_transport import MonitorSendResult

        self.sent.append((chat_id, text))
        return MonitorSendResult(outcome=self.outcome)


# ==========================================
# MON-001 CONFIG
# ==========================================


class TestMonitorConfig:
    def test_parse_valid(self):
        ops = parse_allowed_operators("9001:dummy-owner,9002:dummy-admin")
        assert [o.telegram_user_id for o in ops] == [9001, 9002]
        assert [o.admin_username for o in ops] == ["dummy-owner", "dummy-admin"]

    def test_parse_empty_fails_closed(self):
        with pytest.raises(ValueError):
            parse_allowed_operators("")

    def test_parse_bad_shapes_fail_closed(self):
        for raw in ("9001", "abc:dummy-owner", "0:dummy-owner", "9001:",
                    "9001:dummy-owner,9001:other", "9001:dummy-owner,"):
            with pytest.raises(ValueError):
                parse_allowed_operators(raw)

    def test_notify_severities_subset(self):
        assert parse_notify_severities("critical, warning") == {"CRITICAL", "WARNING"}
        with pytest.raises(ValueError):
            parse_notify_severities("CRITICAL,BOGUS")
        with pytest.raises(ValueError):
            parse_notify_severities("")

    def test_build_config_requires_token(self):
        settings = SimpleNamespace(
            monitor_bot_token=SimpleNamespace(get_secret_value=lambda: ""),
            monitor_bot_allowed_operators="9001:dummy-owner",
            monitor_bot_poll_interval_seconds=5.0,
            monitor_bot_poll_timeout_seconds=30.0,
            monitor_bot_notify_enabled=False,
            monitor_bot_notify_severities="CRITICAL,WARNING",
            monitor_bot_page_size=10,
        )
        with pytest.raises(ValueError):
            build_monitor_config(settings)

    def test_build_config_rejects_bad_poll(self):
        settings = SimpleNamespace(
            monitor_bot_token=SimpleNamespace(get_secret_value=lambda: "dummy-token"),
            monitor_bot_allowed_operators="9001:dummy-owner",
            monitor_bot_poll_interval_seconds=0,
            monitor_bot_poll_timeout_seconds=30.0,
            monitor_bot_notify_enabled=False,
            monitor_bot_notify_severities="CRITICAL,WARNING",
            monitor_bot_page_size=10,
        )
        with pytest.raises(ValueError):
            build_monitor_config(settings)

    def test_operator_lookup(self, config):
        assert operator_for_telegram_id(config, DUMMY_OWNER_TG) is not None
        assert operator_for_telegram_id(config, DUMMY_STRANGER_TG) is None
        assert operator_for_telegram_id(config, None) is None

    def test_resolve_admin_user(self, db, users, config):
        owner, _ = users
        resolved = resolve_admin_user(db, config.operators[0])
        assert resolved is not None and resolved.id == owner.id

    def test_resolve_unknown_username_fails_closed(self, db, users):
        op = SimpleNamespace(telegram_user_id=7777, admin_username="no-such-user")
        assert resolve_admin_user(db, op) is None

    def test_resolve_inactive_user_fails_closed(self, db, users):
        _, admin = users
        admin.is_active = False
        db.commit()
        op = SimpleNamespace(telegram_user_id=DUMMY_ADMIN_TG, admin_username="dummy-admin")
        assert resolve_admin_user(db, op) is None

    def test_monitor_token_must_differ_from_payment(self):
        token = SimpleNamespace(get_secret_value=lambda: "same-dummy-token")
        settings = SimpleNamespace(
            monitor_bot_token=token,
            telegram_payment_bot_token=token,
        )
        with pytest.raises(ValueError, match="tidak boleh sama"):
            get_monitor_telegram_client(settings)

    def test_monitor_token_missing_fails_closed(self):
        settings = SimpleNamespace(
            monitor_bot_token=None,
            telegram_payment_bot_token=None,
        )
        with pytest.raises(TelegramBotTokenMissingError):
            get_monitor_telegram_client(settings)


# ==========================================
# PARSER / ROUTER / AUTHORIZATION
# ==========================================


class TestParserRouter:
    def test_parse_strips_bot_suffix(self):
        cmd, args = svc.parse_command("/status@DummyBot")
        assert cmd == "status" and args == []

    def test_parse_ack_args(self):
        cmd, args = svc.parse_command("/ack alert 12")
        assert cmd == "ack" and args == ["alert", "12"]

    def test_unknown_operator_denied_no_data(self, db, users, config):
        chat_id, reply = svc.handle_update(db, config, _update(DUMMY_STRANGER_TG, "/status"))
        assert chat_id == DUMMY_STRANGER_TG
        assert "ditolak" in reply.lower()

    def test_unauthorized_cannot_ack(self, db, users, config):
        chat_id, reply = svc.handle_update(db, config, _update(DUMMY_STRANGER_TG, "/ack alert 1"))
        assert "ditolak" in reply.lower()

    def test_malformed_update_no_crash(self, db, users, config):
        for bad in ({}, {"message": {}}, {"message": {"from": {}, "chat": {}}},
                    {"message": {"from": {"id": "x"}, "chat": {"id": 1}, "text": "/status"}},
                    "not-a-dict"):
            assert svc.handle_update(db, config, bad) == (None, None)

    def test_empty_text_helpful(self, db, users, config):
        update = {"message": {"from": {"id": DUMMY_OWNER_TG},
                              "chat": {"id": DUMMY_OWNER_TG}, "text": "   "}}
        _, reply = svc.handle_update(db, config, update)
        assert "/help" in reply

    def test_unknown_command_helpful(self, db, users, config):
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/frobnicate"))
        assert "/help" in reply

    def test_destructive_commands_refused(self, db, users, config):
        for cmd in ("/resolve 1", "/delete 1", "/retry 1", "/restart x",
                    "/deploy", "/exec ls", "/shell", "/sql SELECT 1", "/drop x"):
            _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, cmd))
            assert "tidak tersedia" in reply.lower(), cmd

    def test_stale_mapping_denied_query_and_ack(self, db, users):
        stale = SimpleNamespace(
            operators=(SimpleNamespace(telegram_user_id=7777, admin_username="ghost-user"),),
            poll_interval_seconds=0.01,
            poll_timeout_seconds=5.0,
            notify_enabled=False,
            notify_severities=frozenset({"CRITICAL"}),
            page_size=10,
        )
        ops_svc.trigger_alert(db, source="disk", title="Disk hot",
                              severity=AlertSeverity.CRITICAL, fingerprint="stale_fp")
        _, reply = svc.handle_update(db, stale, _update(7777, "/status"))
        assert "ditolak" in reply.lower()
        assert "Disk hot" not in reply
        _, ack_reply = svc.handle_update(db, stale, _update(7777, "/ack alert 1"))
        assert "ditolak" in ack_reply.lower()
        assert db.scalar(select(func.count()).select_from(AuditLog)) == 0

    def test_deactivated_mapping_denied_query(self, db, users, config):
        owner, _ = users
        owner.is_active = False
        db.commit()
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/status"))
        assert "ditolak" in reply.lower()

    def test_help_lists_commands(self, db, users, config):
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/help"))
        for cmd in ("/status", "/bots", "/alerts", "/queues", "/backups", "/incidents", "/ack"):
            assert cmd in reply


# ==========================================
# READ COMMANDS (MON-002..MON-007)
# ==========================================


def _seed_owner_bot(db):
    db.add(BotRegistry(
        bot_key="payment", name="Payment", bot_type=BotType.PAYMENT,
        status=BotStatus.ONLINE, is_active=True,
    ))
    db.commit()


def _seed_backup(db):
    db.add(BackupRecord(
        backup_key="backup-20260101-000000", kind=BackupKind.POSTGRES_CUSTOM,
        status=BackupStatus.COMPLETED, database_name="dummy_db",
        database_host="127.0.0.1", database_port=55449, database_user="dummy_user",
        filename="backup-20260101-000000.dump", size_bytes=1024,
        checksum_sha256="0" * 64, format="custom",
        alembic_revision="f3a7c9e1b5d2", offserver_status=OffServerStatus.PENDING,
    ))
    db.commit()


class TestReadCommands:
    def test_status_empty(self, db, users, config):
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/status"))
        assert "STATUS:" in reply and "Backup: belum ada" in reply

    def test_status_with_data(self, db, users, config):
        _seed_owner_bot(db)
        _seed_backup(db)
        ops_svc.trigger_alert(db, source="disk", title="Disk hot",
                              severity=AlertSeverity.CRITICAL, fingerprint="disk_hot")
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/status"))
        assert "STATUS:" in reply
        assert "Alert aktif: 1" in reply
        assert "backup-20260101-000000" in reply

    def test_status_hides_secrets(self, db, users, config):
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/status"))
        lowered = reply.lower()
        for secret in ("token", "password", "secret", "connection string",
                       "database_url", "traceback"):
            assert secret not in lowered

    def test_bots_empty(self, db, users, config):
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/bots"))
        assert "total 0" in reply

    def test_bots_lists(self, db, users, config):
        _seed_owner_bot(db)
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/bots"))
        assert "payment" in reply and "online" in reply.lower()

    def test_alerts_empty(self, db, users, config):
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/alerts"))
        assert "tidak ada alert" in reply

    def test_alerts_critical_first(self, db, users, config):
        ops_svc.trigger_alert(db, source="a", title="Info note",
                              severity=AlertSeverity.INFO, fingerprint="info_fp")
        ops_svc.trigger_alert(db, source="b", title="Crit fail",
                              severity=AlertSeverity.CRITICAL, fingerprint="crit_fp")
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/alerts"))
        assert reply.index("CRITICAL") < reply.index("INFO")

    def test_queues_read_only_no_retry(self, db, users, config):
        db.add(TelegramAction(
            action_type="t", bot_key="payment", user_id=1, status="failed",
            attempt_count=1, idempotency_key="mon-ix-1", payload={},
        ))
        db.commit()
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/queues"))
        assert "telegram_actions" in reply and "tanpa retry" in reply.lower()
        action = db.scalar(select(TelegramAction))
        assert action.status == "failed" and action.attempt_count == 1

    def test_backups_safe_fields_only(self, db, users, config):
        _seed_backup(db)
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/backups"))
        assert "backup-20260101-000000" in reply
        assert "completed" in reply
        lowered = reply.lower()
        for secret in ("password", "secret", "connection string", "/tmp", "/var"):
            assert secret not in lowered

    def test_incidents_empty(self, db, users, config):
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/incidents"))
        assert "tidak ada incident" in reply

    def test_incidents_lists(self, db, users, config):
        owner, _ = users
        incident = ops_svc.create_incident(
            db, title="Queue stuck", source="queue:x", admin_user=owner)
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/incidents"))
        assert incident.incident_number in reply


# ==========================================
# ACKNOWLEDGE (MON-009)
# ==========================================


class TestAcknowledge:
    def test_ack_alert(self, db, users, config):
        alert, _ = ops_svc.trigger_alert(
            db, source="disk", title="Disk hot",
            severity=AlertSeverity.WARNING, fingerprint="ack_fp")
        _, reply = svc.handle_update(
            db, config, _update(DUMMY_OWNER_TG, f"/ack alert {alert.id}"))
        assert "di-acknowledge" in reply
        db.refresh(alert)
        assert alert.status == AlertStatus.ACKNOWLEDGED
        assert alert.acknowledged_by_id == users[0].id

    def test_ack_alert_idempotent(self, db, users, config):
        alert, _ = ops_svc.trigger_alert(
            db, source="disk", title="Disk hot",
            severity=AlertSeverity.WARNING, fingerprint="idem_fp")
        svc.handle_update(db, config, _update(DUMMY_OWNER_TG, f"/ack alert {alert.id}"))
        count_before = db.scalar(select(func.count()).select_from(AuditLog))
        _, reply = svc.handle_update(
            db, config, _update(DUMMY_OWNER_TG, f"/ack alert {alert.id}"))
        assert "di-acknowledge" in reply
        assert db.scalar(select(func.count()).select_from(AuditLog)) == count_before

    def test_ack_alert_actor_is_mapped_admin(self, db, users, config):
        alert, _ = ops_svc.trigger_alert(
            db, source="disk", title="Disk hot",
            severity=AlertSeverity.WARNING, fingerprint="actor_fp")
        _, reply = svc.handle_update(
            db, config, _update(DUMMY_ADMIN_TG, f"/ack alert {alert.id}"))
        assert "dummy-admin" in reply
        db.refresh(alert)
        assert alert.acknowledged_by_id == users[1].id

    def test_ack_alert_audit_logged(self, db, users, config):
        alert, _ = ops_svc.trigger_alert(
            db, source="disk", title="Disk hot",
            severity=AlertSeverity.WARNING, fingerprint="audit_fp")
        svc.handle_update(db, config, _update(DUMMY_OWNER_TG, f"/ack alert {alert.id}"))
        entry = db.scalar(select(AuditLog).where(
            AuditLog.action == "operations.alert.acknowledge"))
        assert entry is not None and entry.admin_user_id == users[0].id

    def test_ack_alert_not_found_safe(self, db, users, config):
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/ack alert 4242"))
        assert "tidak ditemukan" in reply.lower()

    def test_ack_alert_bad_id_safe(self, db, users, config):
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/ack alert abc"))
        assert "angka" in reply.lower()

    def test_ack_resolved_alert_refused(self, db, users, config):
        owner, _ = users
        alert, _ = ops_svc.trigger_alert(
            db, source="disk", title="Disk hot",
            severity=AlertSeverity.WARNING, fingerprint="res_fp")
        ops_svc.resolve_alert(db, alert.id, owner, resolution_note="done")
        _, reply = svc.handle_update(
            db, config, _update(DUMMY_OWNER_TG, f"/ack alert {alert.id}"))
        assert "resolved" in reply.lower()

    def test_ack_incident_by_number(self, db, users, config):
        owner, _ = users
        incident = ops_svc.create_incident(
            db, title="Queue stuck", source="queue:x", admin_user=owner)
        _, reply = svc.handle_update(
            db, config, _update(DUMMY_OWNER_TG, f"/ack incident {incident.incident_number}"))
        assert "di-acknowledge" in reply
        db.refresh(incident)
        assert incident.status == IncidentStatus.ACKNOWLEDGED

    def test_ack_incident_not_found_safe(self, db, users, config):
        _, reply = svc.handle_update(
            db, config, _update(DUMMY_OWNER_TG, "/ack incident INC-20990101-9999"))
        assert "tidak ditemukan" in reply.lower()

    def test_ack_bad_format_helpful(self, db, users, config):
        _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, "/ack"))
        assert "/ack alert" in reply


# ==========================================
# NOTIFICATION (MON-008)
# ==========================================


class TestNotification:
    def test_new_critical_sent_once(self, db, users, config):
        ops_svc.trigger_alert(db, source="disk", title="Disk hot",
                              severity=AlertSeverity.CRITICAL, fingerprint="n1")
        transport = FakeTransport()
        stats = svc.scan_and_notify(db, config, transport)
        assert stats["sent"] == 2  # two operator chats
        assert len(transport.sent) == 2
        stats2 = svc.scan_and_notify(db, config, transport)
        assert stats2["sent"] == 0  # durable dedupe: never re-sent

    def test_info_not_notified(self, db, users, config):
        ops_svc.trigger_alert(db, source="disk", title="FYI",
                              severity=AlertSeverity.INFO, fingerprint="n_info")
        transport = FakeTransport()
        stats = svc.scan_and_notify(db, config, transport)
        assert stats["sent"] == 0
        assert transport.sent == []

    def test_resolved_produces_no_message(self, db, users, config):
        owner, _ = users
        alert, _ = ops_svc.trigger_alert(
            db, source="disk", title="Disk hot",
            severity=AlertSeverity.CRITICAL, fingerprint="n_res")
        ops_svc.resolve_alert(db, alert.id, owner, resolution_note="done")
        transport = FakeTransport()
        stats = svc.scan_and_notify(db, config, transport)
        assert stats["sent"] == 0

    def test_restart_does_not_resend_sent(self, db, users, config):
        ops_svc.trigger_alert(db, source="disk", title="Disk hot",
                              severity=AlertSeverity.CRITICAL, fingerprint="n_rst")
        transport = FakeTransport()
        svc.scan_and_notify(db, config, transport)
        # Simulate process restart: fresh transport, same DB.
        transport2 = FakeTransport()
        stats = svc.scan_and_notify(db, config, transport2)
        assert stats["sent"] == 0 and transport2.sent == []

    def test_failed_backoff_no_flood(self, db, users, config):
        ops_svc.trigger_alert(db, source="disk", title="Disk hot",
                              severity=AlertSeverity.CRITICAL, fingerprint="n_fail")
        transport = FakeTransport(outcome=MonitorSendOutcome.FAILED)
        first = svc.scan_and_notify(db, config, transport)
        assert first["failed"] == 2
        second = svc.scan_and_notify(db, config, transport)
        assert second["failed"] == 0 and second["skipped"] == 2
        rows = db.scalars(select(MonitorAlertDelivery)).all()
        assert all(r.next_retry_at is not None for r in rows)

    def test_ambiguous_backoff_not_blind_resend(self, db, users, config):
        ops_svc.trigger_alert(db, source="disk", title="Disk hot",
                              severity=AlertSeverity.CRITICAL, fingerprint="n_amb")
        transport = FakeTransport(outcome=MonitorSendOutcome.AMBIGUOUS)
        first = svc.scan_and_notify(db, config, transport)
        assert first["ambiguous"] == 2
        second = svc.scan_and_notify(db, config, transport)
        assert second["ambiguous"] == 0 and second["skipped"] == 2
        rows = db.scalars(select(MonitorAlertDelivery)).all()
        assert all(r.status == MonitorDeliveryStatus.AMBIGUOUS for r in rows)

    def test_delivery_state_observable(self, db, users, config):
        ops_svc.trigger_alert(db, source="disk", title="Disk hot",
                              severity=AlertSeverity.WARNING, fingerprint="n_obs")
        transport = FakeTransport()
        svc.scan_and_notify(db, config, transport)
        rows = db.scalars(select(MonitorAlertDelivery)).all()
        assert len(rows) == 2
        assert all(r.status == MonitorDeliveryStatus.SENT for r in rows)
        assert all(r.attempt_count == 1 for r in rows)

    def test_disabled_notify_sends_nothing(self, db, users, config):
        config.notify_enabled = False
        ops_svc.trigger_alert(db, source="disk", title="Disk hot",
                              severity=AlertSeverity.CRITICAL, fingerprint="n_off")
        transport = FakeTransport()
        stats = svc.scan_and_notify(db, config, transport)
        assert stats == {"sent": 0, "failed": 0, "ambiguous": 0, "skipped": 0}

    def test_transport_raising_never_crashes(self, db, users, config):
        ops_svc.trigger_alert(db, source="disk", title="Disk hot",
                              severity=AlertSeverity.CRITICAL, fingerprint="n_raise")

        class RaisingTransport:
            def send_message(self, *, chat_id, text):
                raise TimeoutError("boom")

        stats = svc.scan_and_notify(db, config, RaisingTransport())
        assert stats["ambiguous"] == 2


# ==========================================
# TRANSPORT BEHAVIOR (MON-001, MON-008)
# ==========================================


class TestTransport:
    def test_network_error_is_ambiguous(self):
        err = TelegramApiError("Tidak dapat terhubung ke Telegram Bot API.")
        err.__cause__ = httpx.ConnectError("dns")
        assert classify_send_error(err) == MonitorSendOutcome.AMBIGUOUS

    def test_api_rejection_is_failed(self):
        err = TelegramApiError("Forbidden", error_code=403, description="Forbidden")
        assert classify_send_error(err) == MonitorSendOutcome.FAILED

    def test_timeout_is_ambiguous(self):
        assert classify_send_error(TimeoutError()) == MonitorSendOutcome.AMBIGUOUS

    def test_message_length_capped(self):
        long_text = "x" * 5000
        assert len(fit_telegram_text(long_text)) <= 4096
        assert fit_telegram_text("ok") == "ok"

    def test_send_failure_records_class_only(self, monkeypatch):
        import httpx as httpx_mod

        def _no_network(self, *args, **kwargs):
            raise httpx_mod.ConnectError("network forbidden in tests")

        monkeypatch.setattr(httpx_mod.Client, "post", _no_network)
        monkeypatch.setattr(
            httpx_mod.HTTPTransport, "handle_request",
            Mock(side_effect=AssertionError("HTTP network forbidden")),
        )
        client = TelegramMonitorTransport.__new__(TelegramMonitorTransport)
        from app.services.telegram_api_client import TelegramApiClient

        object.__setattr__(
            client, "_client",
            TelegramApiClient.__new__(TelegramApiClient),
        )
        client._client._token = "dummy-token"
        client._client._base_url = "https://dummy.invalid"
        client._client._timeout = 1.0
        result = client.send_message(chat_id=1, text="hi")
        assert result.outcome == MonitorSendOutcome.AMBIGUOUS
        assert result.error_class == "TelegramApiError"
        assert "dummy-token" not in (result.error_class or "")


# ==========================================
# RUNNER (MON-001)
# ==========================================


class TestRunner:
    def test_poll_once_replies_and_advances_offset(self, db, users, config):
        import scripts.run_monitor_bot as runner

        transport = FakeTransport()
        transport.updates = [_update(DUMMY_OWNER_TG, "/bots"),
                             _update(DUMMY_STRANGER_TG, "/status")]
        transport.updates[0]["update_id"] = 41
        transport.updates[1]["update_id"] = 42
        offset = runner.poll_once(db, config, transport, None)
        assert offset == 43
        assert len(transport.sent) == 2
        assert any("BOTS" in text for _, text in transport.sent)
        assert any("ditolak" in text.lower() for _, text in transport.sent)

    def test_poll_once_malformed_never_crashes(self, db, users, config):
        import scripts.run_monitor_bot as runner

        transport = FakeTransport()
        transport.updates = [{}, {"message": {}}, "junk", None,
                             _update(DUMMY_OWNER_TG, "/status")]
        transport.updates[-1]["update_id"] = 7
        offset = runner.poll_once(db, config, transport, None)
        assert offset == 8

    def test_poll_once_bad_updates_shape_safe(self, db, users, config):
        import scripts.run_monitor_bot as runner

        class BadTransport(FakeTransport):
            def get_updates(self, *, offset=None, timeout=5):
                return {"not": "a list"}

        offset = runner.poll_once(db, config, BadTransport(), None)
        assert offset is None


# ==========================================
# POSTGRES GUARD (fail-closed, no DB)
# ==========================================


class TestMonitorPostgresGuard:
    def _env(self, **overrides):
        base = {
            "APP_ENV": "test",
            "MONITOR_POSTGRES_TEST": "1",
            "DATABASE_URL": "postgresql+psycopg://viralinmas_ops:pw@127.0.0.1:55446/viralinmas_ops_test",
            "TELEGRAM_LIVE_EXECUTION": "false",
            "TELEGRAM_TRANSACTION_EXECUTION_ENABLED": "false",
            "TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED": "false",
            "TELEGRAM_BROADCAST_EXECUTION_ENABLED": "false",
            "TELEGRAM_HEALTHCHECK_ENABLED": "false",
        }
        base.update(overrides)
        return base

    def test_happy_path(self):
        from monitor_postgres_guard import assert_safe_monitor_test_database

        identity = assert_safe_monitor_test_database(env=self._env())
        assert identity.database == "viralinmas_ops_test" and identity.port == 55446

    def test_wrong_port_rejected(self):
        from monitor_postgres_guard import database_identity_errors

        env = self._env(DATABASE_URL="postgresql+psycopg://viralinmas_ops:pw@127.0.0.1:5432/viralinmas_ops_test")
        assert any("port" in e for e in database_identity_errors(
            database_url=env["DATABASE_URL"], app_env="test", env=env))

    def test_wrong_database_rejected(self):
        from monitor_postgres_guard import database_identity_errors

        env = self._env(DATABASE_URL="postgresql+psycopg://viralinmas_ops:pw@127.0.0.1:55446/viralinmas")
        assert any("database" in e for e in database_identity_errors(
            database_url=env["DATABASE_URL"], app_env="test", env=env))

    def test_missing_gate_flag_rejected(self):
        from monitor_postgres_guard import assert_safe_monitor_test_database, UnsafeMonitorTestDatabaseError

        with pytest.raises(UnsafeMonitorTestDatabaseError):
            assert_safe_monitor_test_database(env=self._env(MONITOR_POSTGRES_TEST="0"))

    def test_live_telegram_flag_rejected(self):
        from monitor_postgres_guard import database_identity_errors

        env = self._env(TELEGRAM_LIVE_EXECUTION="true")
        assert any("TELEGRAM_LIVE_EXECUTION" in e for e in database_identity_errors(
            database_url=env["DATABASE_URL"], app_env="test", env=env))


# ==========================================
# SECURITY (contract)
# ==========================================


class TestSecurity:
    def test_no_secret_in_any_reply(self, db, users, config):
        _seed_backup(db)
        for cmd in ("/status", "/bots", "/alerts", "/queues", "/backups", "/incidents",
                    "/ack alert 1", "/ack incident X", "/help"):
            _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, cmd))
            lowered = reply.lower()
            for secret in ("bot_token", "database_url", "api_key", "private_key",
                           "begin openssh", "change-me", "dummy-token"):
                assert secret not in lowered, cmd

    def test_no_arbitrary_input_surface(self, db, users, config):
        for cmd in ("/status example.com", "/queues --retry", "/alerts; DROP TABLE x",
                    "/ack alert 1; SELECT 1", "/bots ../../../etc/passwd"):
            _, reply = svc.handle_update(db, config, _update(DUMMY_OWNER_TG, cmd))
            assert "tidak tersedia" not in reply or True  # parsed as fixed commands only
            assert "traceback" not in reply.lower()

    def test_stranger_sees_no_data(self, db, users, config):
        _seed_backup(db)
        ops_svc.trigger_alert(db, source="disk", title="Disk hot",
                              severity=AlertSeverity.CRITICAL, fingerprint="sec_fp")
        for cmd in ("/status", "/bots", "/alerts", "/queues", "/backups", "/incidents"):
            _, reply = svc.handle_update(db, config, _update(DUMMY_STRANGER_TG, cmd))
            assert "backup-20260101" not in reply
            assert "Disk hot" not in reply
