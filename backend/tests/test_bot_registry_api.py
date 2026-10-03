"""Focused Bot Registry V1 API and heartbeat contract coverage."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, Integer, JSON, MetaData, create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.password import hash_password
from app.auth.session import get_current_admin
from app.core.config import settings
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminLoginAttempt,
    AdminPermission,
    AdminPermissionName,
    AdminRole,
    AdminUser,
    AuditLog,
    BotRegistry,
    BotStatus,
    BotType,
)


OWNER_PASSWORD = "SyntheticOwnerReauth12345!"
OWNER_PASSWORD_HASH = hash_password(OWNER_PASSWORD)


OWNER_ID = 970
ADMIN_ID = 971
HEARTBEAT_SECRET = "test-heartbeat-secret"


def _create_test_env():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in (
        AdminUser, AdminPermission, AuditLog, BotRegistry,
        AdminLoginAttempt,
    ):
        model.__table__.to_metadata(metadata)
    for table in metadata.tables.values():
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
            if column.primary_key and isinstance(column.type, BigInteger):
                column.type = Integer()
    metadata.create_all(engine)

    db = Session(engine, expire_on_commit=False)
    owner = AdminUser(
        id=OWNER_ID,
        username="registry-owner",
        password_hash=OWNER_PASSWORD_HASH,
        role=AdminRole.OWNER,
        is_active=True,
    )
    admin = AdminUser(
        id=ADMIN_ID,
        username="registry-admin",
        password_hash="fake",
        role=AdminRole.ADMIN,
        is_active=True,
    )
    db.add_all(
        [
            owner,
            admin,
            AdminPermission(
                admin_user_id=ADMIN_ID,
                permission=AdminPermissionName.BOTS_READ.value,
            ),
        ]
    )
    db.commit()

    previous_overrides = app.dependency_overrides.copy()
    previous_secret = settings.bot_heartbeat_secret
    app.dependency_overrides[get_db] = lambda: db
    settings.bot_heartbeat_secret = HEARTBEAT_SECRET
    client = TestClient(app)

    def cleanup():
        settings.bot_heartbeat_secret = previous_secret
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)
        db.close()
        engine.dispose()

    return client, db, owner, admin, cleanup


@pytest.fixture()
def registry_env():
    env = _create_test_env()
    yield env
    env[-1]()


def _as_user(user):
    app.dependency_overrides[get_current_admin] = lambda: user


def _payload(bot_key="payment", telegram_bot_id=None):
    return {
        "bot_key": bot_key,
        "name": f"{bot_key.title()} Bot",
        "bot_type": "payment",
        "telegram_bot_id": telegram_bot_id,
        "username": f"{bot_key}_bot",
        "owner_password": OWNER_PASSWORD,
    }


def test_owner_can_create_and_admin_can_read_list(registry_env):
    client, _, owner, admin, _ = registry_env
    _as_user(owner)
    created = client.post("/api/v1/bots", json=_payload()).json()["data"]
    assert created["bot_key"] == "payment"
    assert created["status"] == "unknown"

    _as_user(admin)
    listed = client.get("/api/v1/bots")
    assert listed.status_code == 200
    assert listed.json()["data"][0]["bot_key"] == "payment"


def test_admin_cannot_create_or_update_owner_can_update(registry_env):
    client, _, owner, admin, _ = registry_env
    _as_user(admin)
    assert client.post("/api/v1/bots", json=_payload()).status_code == 403

    _as_user(owner)
    bot = client.post("/api/v1/bots", json=_payload()).json()["data"]
    _as_user(admin)
    assert client.patch(f"/api/v1/bots/{bot['id']}", json={"name": "Nope", "owner_password": OWNER_PASSWORD}).status_code == 403

    _as_user(owner)
    updated = client.patch(
        f"/api/v1/bots/{bot['id']}",
        json={"name": "Renamed Payment", "owner_password": OWNER_PASSWORD},
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["name"] == "Renamed Payment"


def test_duplicate_identity_fields_conflict_and_bot_key_is_immutable(registry_env):
    client, _, owner, _, _ = registry_env
    _as_user(owner)
    created = client.post(
        "/api/v1/bots",
        json=_payload(telegram_bot_id="100"),
    ).json()["data"]
    assert client.post(
        "/api/v1/bots",
        json=_payload("payment-copy", telegram_bot_id="100"),
    ).status_code == 409
    unchanged = client.patch(
        f"/api/v1/bots/{created['id']}",
        json={"bot_key": "changed", "owner_password": OWNER_PASSWORD},
    )
    assert unchanged.status_code == 200
    assert unchanged.json()["data"]["bot_key"] == "payment"


def test_heartbeat_requires_configured_secret_and_rejects_invalid_credentials(registry_env):
    client, _, owner, _, _ = registry_env
    _as_user(owner)
    client.post("/api/v1/bots", json=_payload())

    assert client.post("/api/v1/bots/payment/heartbeat", json={}).status_code == 401
    assert client.post(
        "/api/v1/bots/payment/heartbeat",
        headers={"X-Heartbeat-Secret": "wrong"},
        json={},
    ).status_code == 401

    settings.bot_heartbeat_secret = ""
    assert client.post(
        "/api/v1/bots/payment/heartbeat",
        headers={"X-Heartbeat-Secret": HEARTBEAT_SECRET},
        json={},
    ).status_code == 503

    settings.bot_heartbeat_secret = "change-me-heartbeat"
    assert client.post(
        "/api/v1/bots/payment/heartbeat",
        headers={"X-Heartbeat-Secret": "change-me-heartbeat"},
        json={},
    ).status_code == 503


def test_valid_heartbeat_updates_timestamp_and_status(registry_env):
    client, db, owner, _, _ = registry_env
    _as_user(owner)
    client.post("/api/v1/bots", json=_payload())
    before = datetime.now(timezone.utc)

    response = client.post(
        "/api/v1/bots/payment/heartbeat",
        headers={"X-Heartbeat-Secret": HEARTBEAT_SECRET},
        json={"status": "degraded"},
    )
    assert response.status_code == 200
    data = response.json()["data"]
    heartbeat_at = datetime.fromisoformat(data["last_seen_at"])
    if heartbeat_at.tzinfo is None:
        heartbeat_at = heartbeat_at.replace(tzinfo=timezone.utc)
    assert data["status"] == "degraded"
    assert heartbeat_at >= before

    assert client.post(
        "/api/v1/bots/unknown/heartbeat",
        headers={"X-Heartbeat-Secret": HEARTBEAT_SECRET},
        json={},
    ).status_code == 404
    assert client.post(
        "/api/v1/bots/payment/heartbeat",
        headers={"X-Heartbeat-Secret": HEARTBEAT_SECRET},
        json={"status": "offline"},
    ).status_code == 422

    bot = db.query(BotRegistry).one()
    bot.last_seen_at = datetime.now(timezone.utc) - timedelta(seconds=301)
    db.commit()
    details = client.get(f"/api/v1/bots/{bot.id}")
    assert details.status_code == 200
    assert details.json()["data"]["status"] == "offline"


def test_summary_counts_effective_status_and_active_state(registry_env):
    client, db, owner, _, _ = registry_env
    _as_user(owner)
    client.post("/api/v1/bots", json=_payload("online"))
    client.post("/api/v1/bots", json=_payload("degraded"))
    client.post("/api/v1/bots", json=_payload("unknown"))
    client.post("/api/v1/bots", json=_payload("inactive"))
    bots = {bot.bot_key: bot for bot in db.query(BotRegistry).all()}
    now = datetime.now(timezone.utc)
    bots["online"].status = BotStatus.ONLINE
    bots["online"].last_seen_at = now
    bots["degraded"].status = BotStatus.DEGRADED
    bots["degraded"].last_seen_at = now
    bots["inactive"].is_active = False
    bots["inactive"].status = BotStatus.ONLINE
    bots["inactive"].last_seen_at = now - timedelta(seconds=301)
    db.commit()

    summary = client.get("/api/v1/bots/monitoring/summary")
    assert summary.status_code == 200
    assert summary.json()["data"] == {
        "total": 4,
        "online": 1,
        "offline": 1,
        "degraded": 1,
        "unknown": 1,
        "active": 3,
        "inactive": 1,
    }
