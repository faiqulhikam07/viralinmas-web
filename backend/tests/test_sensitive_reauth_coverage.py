"""WEB-AUTH-09 covered-mutation fresh OWNER re-auth contract (AUTH-010).

Every listed endpoint is a high-risk Web control-plane mutation. The contract is
deliberately narrow and fail-closed:

* an authenticated session alone never reaches the mutation;
* the request body must carry a fresh OWNER password;
* the proof is verified before any target lookup, so a missing or wrong proof
  cannot be used to discover whether the target exists;
* the response is generic, and the submitted password is never persisted,
  logged, or audited;
* the existing ``reauth:*`` DB-backed throttle still applies.

The suite uses only synthetic identities, an in-memory SQLite schema, and no
live provider or Telegram action.
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import (
    BigInteger,
    Integer,
    JSON,
    MetaData,
    create_engine,
    event,
    select,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.password import hash_password
from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminLoginAttempt,
    AdminRole,
    AdminUser,
    AuditLog,
    BotRegistry,
)


OWNER_PASSWORD = "SyntheticOwnerReauth12345!"
WRONG_PASSWORD = "SyntheticWrongPassword12345!"
OWNER_PASSWORD_HASH = hash_password(OWNER_PASSWORD)
OWNER_ID = 990
ADMIN_ID = 991


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"


@pytest.fixture()
def covered_env():
    from app.models.base import Base

    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=OFF")
        cursor.close()

    # Copy every mapped table definition instead of using Base.metadata directly so
    # the production models keep their PostgreSQL defaults and column types.
    metadata = MetaData()
    for table in Base.metadata.sorted_tables:
        copied = table.to_metadata(metadata)
        for column in copied.columns:
            if isinstance(column.type, JSONB):
                # SQLite cannot parse the PostgreSQL `'{}'::jsonb` cast default.
                column.type = JSON()
                if column.server_default is not None:
                    column.server_default = None
            if column.primary_key and isinstance(column.type, BigInteger):
                column.type = Integer()
    metadata.create_all(engine)

    db = Session(engine, expire_on_commit=False)
    owner = AdminUser(
        id=OWNER_ID,
        username="reauth-coverage-owner",
        password_hash=OWNER_PASSWORD_HASH,
        role=AdminRole.OWNER,
        is_active=True,
    )
    admin = AdminUser(
        id=ADMIN_ID,
        username="reauth-coverage-admin",
        password_hash=hash_password("SyntheticAdminPass12345!"),
        role=AdminRole.ADMIN,
        is_active=True,
    )
    db.add_all([owner, admin])
    db.commit()

    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_admin] = lambda: owner
    client = TestClient(app, raise_server_exceptions=False)

    def cleanup():
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)
        db.close()
        engine.dispose()

    try:
        yield client, db, owner, admin
    finally:
        cleanup()


# Each case targets a covered endpoint. Target identifiers intentionally point at
# rows that do not exist: the guard must answer before any target lookup happens,
# so the response must be identical for existing and missing targets.
COVERED_MUTATIONS = (
    ("POST", "/api/v1/admins", {"username": "x", "password": "UserPass12345!"}),
    ("POST", "/api/v1/admins/invites", {"username": "x", "email": "x@example.test"}),
    (
        "PATCH",
        "/api/v1/admins/4242",
        {"is_active": False},
    ),
    (
        "PATCH",
        "/api/v1/admins/4242/permissions",
        {"permissions": ["audit.read"]},
    ),
    (
        "POST",
        "/api/v1/payment/broadcast/jobs/4242/dispatch",
        {"reason": "covered re-auth", "confirmation": "SEND"},
    ),
    (
        "POST",
        "/api/v1/payment/broadcast/jobs/4242/cancel",
        {"reason": "covered re-auth", "confirmation": "CANCEL"},
    ),
    (
        "POST",
        "/api/v1/telegram-actions/4242/cancel",
        {"confirmation": "CANCEL", "reason": "covered re-auth"},
    ),
    (
        "POST",
        "/api/v1/telegram-actions/4242/retry",
        {"confirmation": "RETRY", "reason": "covered re-auth"},
    ),
    (
        "POST",
        "/api/v1/telegram-actions/4242/transaction-recovery",
        {
            "confirmation": "RECOVER",
            "resolution": "DELIVERED",
            "reason": "covered re-auth",
            "telegram_message_id": 1,
            "telegram_chat_id": 2,
        },
    ),
    (
        "POST",
        "/api/v1/payment/manual-sales",
        {
            "request_id": "reauth-sale-1",
            "user_id": 1001,
            "package_id": 51,
            "amount": 1000,
        },
    ),
    (
        "POST",
        "/api/v1/payment/manual-claims",
        {"request_id": "reauth-claim-1", "package_id": 51, "amount": 1000},
    ),
    (
        "POST",
        "/api/v1/payment/manual-claims/RCLAIM/redeem",
        {"request_id": "reauth-redeem-1", "user_id": 1001},
    ),
    (
        "POST",
        "/api/v1/payment/memberships/4242/packages/51/revoke",
        {"confirmation": "REVOKE", "reason": "covered re-auth"},
    ),
    (
        "POST",
        "/api/v1/payment/memberships/4242/packages/51/restore",
        {"confirmation": "RESTORE", "reason": "covered re-auth"},
    ),
    (
        "POST",
        "/api/v1/payment/rejoin/4242/approve",
        {"confirmation": "APPROVE"},
    ),
    (
        "POST",
        "/api/v1/payment/rejoin/4242/reject",
        {"confirmation": "REJECT", "reason": "covered re-auth"},
    ),
    (
        "POST",
        "/api/v1/payment/transactions/4242/approve",
        {"confirmation": "APPROVE"},
    ),
    (
        "POST",
        "/api/v1/payment/transactions/4242/reject",
        {"confirmation": "REJECT", "reason": "covered re-auth"},
    ),
    (
        "POST",
        "/api/v1/bot-blocklist/block",
        {"user_id": 4242, "reason": "covered re-auth", "confirmation": "BLOCK"},
    ),
    (
        "POST",
        "/api/v1/bot-blocklist/4242/unblock",
        {"reason": "covered re-auth", "confirmation": "UNBLOCK"},
    ),
    (
        "POST",
        "/api/v1/bots",
        {"bot_key": "covered", "name": "Covered", "bot_type": "payment"},
    ),
    ("PATCH", "/api/v1/bots/4242", {"name": "Covered"}),
    ("POST", "/api/v1/bot-definitions", {"key": "covered", "product_id": 1}),
    ("PATCH", "/api/v1/bot-definitions/4242", {"is_active": False}),
    (
        "POST",
        "/api/v1/bot-definitions/4242/releases",
        {"version": "1.0.0", "is_current": True},
    ),
    (
        "PATCH",
        "/api/v1/bot-definitions/4242/releases/4243",
        {"is_current": False},
    ),
    (
        "POST",
        "/api/v1/bot-instances",
        {"instance_key": "covered", "definition_id": 1, "ownership": "internal"},
    ),
    (
        "POST",
        "/api/v1/bot-instances/rental",
        {
            "rental_entitlement_id": 1,
            "definition_id": 1,
            "instance_key": "covered-rental",
        },
    ),
    (
        "POST",
        "/api/v1/bot-instances/4242/lifecycle",
        {"is_active": False},
    ),
    # === Payment support tickets ===
    (
        "POST",
        "/api/v1/payment/support/4242/reply",
        {"request_id": "reauth-reply-1", "message": "Test reply"},
    ),
    (
        "POST",
        "/api/v1/payment/support/4242/close",
        {"request_id": "reauth-close-1"},
    ),
    (
        "POST",
        "/api/v1/payment/support/4242/reopen",
        {"request_id": "reauth-reopen-1"},
    ),
    # === Payment talents ===
    (
        "PUT",
        "/api/v1/payment/talents/4242",
        {"nama": "Updated", "vs_enabled": False},
    ),
    (
        "DELETE",
        "/api/v1/payment/talents/4242",
        {"confirmation": "HAPUS"},
    ),
    # === Broadcast templates ===
    (
        "PUT",
        "/api/v1/payment/broadcast/templates/4242",
        {
            "name": "Updated Template",
            "media_type": "text",
            "caption": "Updated",
            "reason": "covered re-auth",
            "confirmation": "BROADCAST",
        },
    ),
    # === Payment channels ===
    (
        "PUT",
        "/api/v1/payment/channels/4242",
        {
            "name": "Updated Channel",
            "purpose": "testimonial",
            "access_type": "public",
            "username": "testchannel",
            "reason": "covered re-auth",
            "confirmation": "CHANNEL",
        },
    ),
    (
        "POST",
        "/api/v1/payment/channels/4242/lifecycle",
        {"retired": True, "reason": "covered re-auth", "confirmation": "CHANNEL"},
    ),
    (
        "DELETE",
        "/api/v1/payment/channels/4242",
        {"reason": "covered re-auth", "confirmation": "HAPUS"},
    ),
    # === Payment packages ===
    (
        "PATCH",
        "/api/v1/payment/packages/4242",
        {"nama": "Updated Package"},
    ),
    (
        "POST",
        "/api/v1/payment/packages/4242/lifecycle",
        {"retired": True, "reason": "covered re-auth", "confirmation": "RETIRE"},
    ),
    (
        "DELETE",
        "/api/v1/payment/packages/4242",
        {"reason": "covered re-auth", "confirmation": "HAPUS"},
    ),
    # === Payment promos ===
    (
        "PUT",
        "/api/v1/payment/promos/TESTCODE",
        {"nama": "Updated Promo", "kuota": 1, "type": "fixed", "harga": 1000},
    ),
    (
        "PATCH",
        "/api/v1/payment/promos/TESTCODE/lifecycle",
        {"is_active": False},
    ),
    # === Payment VS Config ===
    (
        "PUT",
        "/api/v1/payment/vs-config/4242",
        {
            "caption": "Updated",
            "image_file_id": "file_xyz",
            "prices": [],
            "reason": "covered re-auth",
            "confirmation": "VCS",
        },
    ),
)


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    COVERED_MUTATIONS,
    ids=[f"{method}-{path}" for method, path, _ in COVERED_MUTATIONS],
)
def test_covered_mutation_requires_owner_password_field(covered_env, method, path, payload):
    client, _, _, _ = covered_env

    response = client.request(method, path, json=payload)

    assert response.status_code == 422, response.text
    assert "owner_password" in response.text


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    COVERED_MUTATIONS,
    ids=[f"{method}-{path}" for method, path, _ in COVERED_MUTATIONS],
)
def test_covered_mutation_fails_closed_on_wrong_password(covered_env, method, path, payload):
    client, db, _, _ = covered_env

    response = client.request(
        method,
        path,
        json={**payload, "owner_password": WRONG_PASSWORD},
    )

    assert response.status_code == 403, response.text
    assert response.json()["detail"] == "Konfirmasi password OWNER gagal."


def test_wrong_password_response_does_not_reveal_target_existence(covered_env):
    client, db, _, _ = covered_env
    existing = BotRegistry(
        bot_key="presence-probe",
        name="Presence Probe",
        bot_type="payment",
    )
    db.add(existing)
    db.commit()

    on_existing = client.patch(
        f"/api/v1/bots/{existing.id}",
        json={"name": "Probe Renamed", "owner_password": WRONG_PASSWORD},
    )
    on_missing = client.patch(
        "/api/v1/bots/987654",
        json={"name": "Probe Renamed", "owner_password": WRONG_PASSWORD},
    )

    assert on_existing.status_code == 403
    assert on_missing.status_code == 403
    # Authorization is decided before the target row is read, so a wrong proof
    # cannot be used to distinguish an existing target from a missing one.
    assert on_existing.json() == on_missing.json()
    assert on_existing.json()["detail"] == "Konfirmasi password OWNER gagal."

    db.refresh(existing)
    assert existing.name == "Presence Probe"


def test_correct_password_unlocks_covered_bot_registry_mutation(covered_env):
    client, db, _, _ = covered_env

    created = client.post(
        "/api/v1/bots",
        json={
            "bot_key": "unlocked",
            "name": "Unlocked Bot",
            "bot_type": "payment",
            "owner_password": OWNER_PASSWORD,
        },
    )

    assert created.status_code == 201, created.text
    bot_id = created.json()["data"]["id"]

    updated = client.patch(
        f"/api/v1/bots/{bot_id}",
        json={"name": "Unlocked Renamed", "owner_password": OWNER_PASSWORD},
    )

    assert updated.status_code == 200, updated.text
    assert updated.json()["data"]["name"] == "Unlocked Renamed"
    assert (
        db.scalar(
            select(BotRegistry).where(BotRegistry.id == bot_id)
        ).name
        == "Unlocked Renamed"
    )


def test_correct_password_unlocks_covered_bot_blocklist_mutation(covered_env):
    client, db, _, _ = covered_env

    blocked = client.post(
        "/api/v1/bot-blocklist/block",
        json={
            "user_id": 778899,
            "reason": "covered re-auth",
            "confirmation": "BLOCK",
            "owner_password": OWNER_PASSWORD,
        },
    )

    assert blocked.status_code == 200, blocked.text
    assert blocked.json()["data"]["is_blocked"] is True

    unblocked = client.post(
        "/api/v1/bot-blocklist/778899/unblock",
        json={
            "reason": "covered re-auth",
            "confirmation": "UNBLOCK",
            "owner_password": OWNER_PASSWORD,
        },
    )

    assert unblocked.status_code == 200, unblocked.text
    assert unblocked.json()["data"]["is_blocked"] is False
    db.rollback()


def test_admin_identity_cannot_use_covered_mutation(covered_env):
    client, db, _, admin = covered_env
    app.dependency_overrides[get_current_admin] = lambda: admin

    response = client.post(
        "/api/v1/bots",
        json={
            "bot_key": "admin-denied",
            "name": "Admin Denied",
            "bot_type": "payment",
            "owner_password": OWNER_PASSWORD,
        },
    )

    assert response.status_code == 403, response.text
    assert (
        db.scalar(select(BotRegistry).where(BotRegistry.bot_key == "admin-denied"))
        is None
    )


def test_reauth_throttle_still_applies_to_covered_mutation(covered_env):
    client, db, _, _ = covered_env
    payload = {
        "bot_key": "throttled",
        "name": "Throttled Bot",
        "bot_type": "payment",
    }

    for _ in range(5):
        assert (
            client.request(
                "POST",
                "/api/v1/bots",
                json={**payload, "owner_password": WRONG_PASSWORD},
            ).status_code
            == 403
        )

    blocked = client.request(
        "POST",
        "/api/v1/bots",
        json={**payload, "owner_password": OWNER_PASSWORD},
    )
    assert blocked.status_code == 403, blocked.text

    stale = datetime.now(timezone.utc) - timedelta(minutes=10)
    for attempt in db.scalars(
        select(AdminLoginAttempt).where(
            AdminLoginAttempt.identifier.like("reauth:%")
        )
    ).all():
        attempt.attempt_at = stale
    db.commit()

    allowed = client.request(
        "POST",
        "/api/v1/bots",
        json={**payload, "owner_password": OWNER_PASSWORD},
    )
    assert allowed.status_code == 201, allowed.text


def test_covered_password_is_never_persisted_or_audited(covered_env):
    client, db, _, _ = covered_env

    for method, path, payload in COVERED_MUTATIONS:
        client.request(
            method,
            path,
            json={**payload, "owner_password": WRONG_PASSWORD},
        )

    persisted = " ".join(
        [row.identifier for row in db.scalars(select(AdminLoginAttempt)).all()]
        + [
            f"{row.action} {row.description} {row.details}"
            for row in db.scalars(select(AuditLog)).all()
        ]
    )

    assert WRONG_PASSWORD not in persisted
    assert OWNER_PASSWORD not in persisted