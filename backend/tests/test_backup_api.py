"""Phase 2B backup API tests (OWNER read-only surface)."""

from unittest.mock import Mock

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, Integer, JSON, MetaData, create_engine, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import AdminRole, AdminUser, AuditLog
from app.models.bot_registry import BotRegistry
from app.models.operations import (
    BackupKind, BackupRecord, BackupStatus, HealthComponent,
    OffServerStatus, OperationalAlert, OperationalIncident,
)
from app.services.telegram_api_client import TelegramApiClient


OWNER_ID = 960
ADMIN_ID = 961

KEEP_TABLES = {
    "admin_users", "audit_logs", "bot_registry",
    "health_components", "operational_alerts", "operational_incidents",
    "backup_records",
}


def _create_test_env(monkeypatch):
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in (AdminUser, AuditLog, BotRegistry, HealthComponent, OperationalAlert, OperationalIncident, BackupRecord):
        model.__table__.to_metadata(metadata)
    for name in [n for n in metadata.tables if n not in KEEP_TABLES]:
        metadata.remove(metadata.tables[name])
    for table in metadata.tables.values():
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
            if column.primary_key and isinstance(column.type, BigInteger):
                column.type = Integer()
    metadata.create_all(engine)

    monkeypatch.setattr(
        TelegramApiClient, "_request",
        Mock(side_effect=AssertionError("Telegram calls forbidden in backup API tests")),
    )
    monkeypatch.setattr(
        httpx.HTTPTransport, "handle_request",
        Mock(side_effect=AssertionError("HTTP network forbidden")),
    )

    previous_overrides = app.dependency_overrides.copy()
    db = Session(engine, expire_on_commit=False)
    owner = AdminUser(
        id=OWNER_ID, username="bk-owner", password_hash="fake",
        role=AdminRole.OWNER, is_active=True,
    )
    admin = AdminUser(
        id=ADMIN_ID, username="bk-admin", password_hash="fake",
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

    return client, db, cleanup


def _seed_backup(db, key="backup-20260917-101500", status="completed"):
    record = BackupRecord(
        backup_key=key,
        kind=BackupKind.POSTGRES_CUSTOM,
        status=BackupStatus(status),
        offserver_status=OffServerStatus.PENDING,
        database_name="viralinmas_ops_backup_test",
        database_host="127.0.0.1",
        database_port=55447,
        database_user="viralinmas_ops_backup",
        filename=f"{key}.dump",
        size_bytes=2048,
        checksum_sha256="a" * 64,
        format="custom",
        alembic_revision="b7c4d1e9f2a3",
        metadata_json={"database": "viralinmas_ops_backup_test"},
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def test_list_backups_owner(monkeypatch):
    client, db, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_backup(db)
        _seed_backup(db, key="backup-20260917-101501", status="failed")
        response = client.get("/api/v1/operations/backups")
        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        assert body["meta"]["total"] == 2
    finally:
        cleanup()


def test_list_backups_status_filter(monkeypatch):
    client, db, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_backup(db)
        _seed_backup(db, key="backup-20260917-101501", status="failed")
        response = client.get("/api/v1/operations/backups", params={"status": "completed"})
        assert response.status_code == 200
        assert response.json()["meta"]["total"] == 1
    finally:
        cleanup()


def test_backup_detail_owner(monkeypatch):
    client, db, cleanup = _create_test_env(monkeypatch)
    try:
        record = _seed_backup(db)
        response = client.get(f"/api/v1/operations/backups/{record.id}")
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["backup_key"] == "backup-20260917-101500"
        assert data["status"] == "completed"
        assert data["checksum_sha256"] == "a" * 64
    finally:
        cleanup()


def test_backup_detail_404(monkeypatch):
    client, db, cleanup = _create_test_env(monkeypatch)
    try:
        response = client.get("/api/v1/operations/backups/9999")
        assert response.status_code == 404
    finally:
        cleanup()


def test_backup_endpoints_reject_admin(monkeypatch):
    client, db, cleanup = _create_test_env(monkeypatch)
    try:
        record = _seed_backup(db)
        app.dependency_overrides[get_current_admin] = lambda: db.get(AdminUser, ADMIN_ID)
        r1 = client.get("/api/v1/operations/backups")
        assert r1.status_code == 403
        r2 = client.get(f"/api/v1/operations/backups/{record.id}")
        assert r2.status_code == 403
    finally:
        cleanup()


def test_backup_response_has_no_paths_or_secrets(monkeypatch):
    client, db, cleanup = _create_test_env(monkeypatch)
    try:
        record = _seed_backup(db)
        response = client.get(f"/api/v1/operations/backups/{record.id}")
        raw = response.text
        assert "C:\\" not in raw and "/tmp" not in raw
        # Host/port/user are NOT exposed either — only the safe database_name.
        assert record.database_host not in raw
        assert str(record.database_port) not in raw
        assert f'"{record.database_user}"' not in raw
        assert "password" not in raw.lower()
        assert "filename" not in raw  # no filesystem path exposure at all
    finally:
        cleanup()
