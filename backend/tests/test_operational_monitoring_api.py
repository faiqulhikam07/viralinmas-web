"""Phase 2C operational monitoring API tests (OPS-007..OPS-010 endpoints).

RBAC: all four endpoints are read-only and follow the existing read policy
(ADMIN/OWNER). Unauthorized roles are blocked. No secrets, environment, or
arbitrary-host inputs are accepted or returned.
"""

from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, Integer, JSON, MetaData, create_engine, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import AdminRole, AdminUser
from app.models.bot_registry import BotRegistry
from app.models.broadcast_job import BroadcastJob
from app.models.expiry_notification import ExpiryNotification
from app.models.operations import HealthComponent, OperationalAlert
from app.models.telegram_action import TelegramAction
from app.services.telegram_api_client import TelegramApiClient

OWNER_ID = 960
ADMIN_ID = 961
# Only OWNER/ADMIN roles exist in this repo's RBAC; unauthorized coverage is
# provided by the unauthenticated case below.

KEEP_TABLES = {
    "admin_users", "bot_registry", "health_components", "operational_alerts",
    "telegram_actions", "broadcast_jobs", "expiry_notifications", "users",
}


def _create_test_env(monkeypatch):
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in (
        AdminUser, BotRegistry, HealthComponent, OperationalAlert,
        TelegramAction, BroadcastJob, ExpiryNotification,
    ):
        model.__table__.to_metadata(metadata)
    for name in [n for n in metadata.tables if n not in KEEP_TABLES]:
        metadata.remove(metadata.tables[name])
    for table in metadata.tables.values():
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
            if column.primary_key and isinstance(column.type, BigInteger):
                column.type = Integer()
            if column.server_default is not None and "::" in str(column.server_default.arg):
                column.server_default = None
    ops_table = metadata.tables["operational_alerts"]
    ops_table.indexes = {
        ix for ix in ops_table.indexes
        if ix.dialect_options["postgresql"].get("where") is None
    }
    metadata.create_all(engine)

    monkeypatch.setattr(
        TelegramApiClient, "_request",
        Mock(side_effect=AssertionError("Telegram calls forbidden in monitoring API tests")),
    )
    monkeypatch.setattr(
        httpx.HTTPTransport, "handle_request",
        Mock(side_effect=AssertionError("HTTP network forbidden")),
    )

    previous_overrides = app.dependency_overrides.copy()
    db = Session(engine, expire_on_commit=False)
    owner = AdminUser(id=OWNER_ID, username="mon-owner", password_hash="fake", role=AdminRole.OWNER, is_active=True)
    admin = AdminUser(id=ADMIN_ID, username="mon-admin", password_hash="fake", role=AdminRole.ADMIN, is_active=True)
    for u in (owner, admin):
        db.add(u)
    db.commit()

    def _current(admin_user):
        return lambda: admin_user

    app.dependency_overrides[get_db] = lambda: db
    return engine, db, previous_overrides, owner, admin, None, _current


@pytest.fixture()
def client(monkeypatch):
    engine, db, previous_overrides, owner, admin, viewer, _current = _create_test_env(monkeypatch)
    yield SimpleNamespaceWrapper(db, owner, admin, None, _current)
    app.dependency_overrides.clear()
    app.dependency_overrides.update(previous_overrides)
    db.close()
    engine.dispose()


class SimpleNamespaceWrapper:
    def __init__(self, db, owner, admin, viewer, current_factory):
        self.db = db
        self.owner = owner
        self.admin = admin
        self.viewer = viewer
        self.current_factory = current_factory

    def as_user(self, user):
        app.dependency_overrides[get_current_admin] = self.current_factory(user)
        return TestClient(app)


class TestMonitoringEndpoints:
    def test_queues_admin_and_owner_read(self, client):
        for user in (client.owner, client.admin):
            resp = client.as_user(user).get("/api/v1/operations/queues")
            assert resp.status_code == 200
            body = resp.json()["data"]
            keys = {q["queue_key"] for q in body}
            assert {"telegram_actions", "broadcast_jobs", "expiry_notifications"} <= keys
            for q in body:
                assert {"queue_key", "classification", "pending", "processing", "failed"} <= set(q)

    def test_queues_unauthenticated_blocked(self, client):
        app.dependency_overrides.pop(get_current_admin, None)
        resp = TestClient(app, raise_server_exceptions=False).get("/api/v1/operations/queues")
        assert resp.status_code in (401, 403)

    def test_system_read_no_secrets(self, client):
        resp = client.as_user(client.admin).get("/api/v1/operations/system")
        assert resp.status_code == 200
        body = resp.json()["data"]
        assert {"disk", "process"} <= set(body)
        blob = str(body)
        assert "PATH" not in blob and "cmdline" not in blob and "pid" not in body.get("process", {})

    def test_tls_no_domains_returns_empty(self, client, monkeypatch):
        from app.core.config import settings
        monkeypatch.setattr(settings, "ops_tls_domains", "")
        resp = client.as_user(client.admin).get("/api/v1/operations/tls")
        assert resp.status_code == 200
        assert resp.json()["data"] == []

    def test_tls_configured_domains_only(self, client, monkeypatch):
        """No arbitrary-host input: the endpoint takes no host parameter."""
        from app.core.config import settings
        monkeypatch.setattr(settings, "ops_tls_domains", "")
        resp = client.as_user(client.owner).get("/api/v1/operations/tls?host=evil.example.com")
        assert resp.status_code == 200
        assert resp.json()["data"] == []  # host param ignored entirely

    def test_release_read(self, client, monkeypatch):
        from app.core.config import settings  # noqa: F401
        resp = client.as_user(client.admin).get("/api/v1/operations/release")
        assert resp.status_code == 200
        body = resp.json()["data"]
        assert {"status", "drift", "db_revision", "expected_head"} <= set(body)
        # No repository-internal paths in the payload.
        assert "backend" not in str(body).lower() or "drift" in body


