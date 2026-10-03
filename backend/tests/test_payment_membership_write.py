"""B07A membership transition safety tests."""

from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, Integer, JSON, MetaData, create_engine, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.password import hash_password
from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminLoginAttempt, AdminRole, AdminUser, AuditLog, BotBlocklist, MemberLink,
    PaymentTransaction, PaymentUser, Promo, PromoReservation,
    TelegramAction, TransactionItem, VipEntitlement, VipPackage,
)
from app.services.telegram_api_client import TelegramApiClient


OWNER_PASSWORD = "SyntheticOwnerReauth12345!"
OWNER_PASSWORD_HASH = hash_password(OWNER_PASSWORD)


MODELS = (
    AdminUser, PaymentUser, VipPackage, PaymentTransaction, TransactionItem,
    TelegramAction, AuditLog, Promo, PromoReservation, VipEntitlement,
    MemberLink, BotBlocklist, AdminLoginAttempt,
)


def restore_body(**changes):
    body = {
        "confirmation": "RESTORE",
        "reason": "Perbaiki membership user",
        "owner_password": OWNER_PASSWORD,
    }
    body.update(changes)
    return body


def revoke_body(**changes):
    body = {
        "confirmation": "REVOKE",
        "reason": "User melanggar aturan",
        "owner_password": OWNER_PASSWORD,
    }
    body.update(changes)
    return body


def _create_test_env(monkeypatch):
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in MODELS:
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
            if column.primary_key and isinstance(column.type, BigInteger):
                column.type = Integer()
        if model is TelegramAction:
            table.c.payload.server_default = None
    metadata.create_all(engine)

    telegram_request = Mock(
        side_effect=AssertionError("Telegram calls forbidden in B07 API tests")
    )
    network_request = Mock(side_effect=AssertionError("HTTP network forbidden"))
    monkeypatch.setattr(TelegramApiClient, "_request", telegram_request)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", network_request)

    previous_overrides = app.dependency_overrides.copy()
    db = Session(engine, expire_on_commit=False)
    owner = AdminUser(
        id=7, username="b07-owner", password_hash=OWNER_PASSWORD_HASH,
        role=AdminRole.OWNER, is_active=True,
    )
    admin = AdminUser(
        id=8, username="b07-admin", password_hash="fake",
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


def _utc_timestamp(value):
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    return value.timestamp()


def _seed_user(db, user_id=1001):
    user = PaymentUser(user_id=user_id, first_name="B07 User", username="b07_user")
    db.add(user)
    db.commit()
    return user


def _seed_package(db, package_id=51, duration_days=30, group_id=-100123):
    package = VipPackage(
        id=package_id, nama="VIP 30 Days", harga=149000,
        duration_days=duration_days, group_id=group_id,
    )
    db.add(package)
    db.commit()
    return package


def _seed_revoked_entitlement(db, user_id=1001, package_id=51, expires_at=None):
    ent = VipEntitlement(
        id=11, user_id=user_id, package_id=package_id,
        status="revoked", source="transaction", source_ref="TRX-OLD",
        expires_at=expires_at,
    )
    db.add(ent)
    db.commit()
    return ent


def _seed_active_entitlement(db, user_id=1001, package_id=51, expires_at=None):
    ent = VipEntitlement(
        id=12, user_id=user_id, package_id=package_id,
        status="active", source="transaction", source_ref="TRX-ACTIVE",
        expires_at=expires_at,
    )
    db.add(ent)
    db.commit()
    return ent


def _seed_inactive_member_link(db, user_id=1001, package_id=51):
    link = MemberLink(
        id=44, user_id=user_id, package_id=package_id,
        status="Dihapus", group_name="VIP Group", chat_id=-100123,
    )
    db.add(link)
    db.commit()
    return link


def _seed_active_member_link(db, user_id=1001, package_id=51):
    link = MemberLink(
        id=45, user_id=user_id, package_id=package_id,
        status="Aktif", group_name="VIP Group", chat_id=-100123,
    )
    db.add(link)
    db.commit()
    return link


def _seed_blocked_user(db, user_id=1001):
    block = BotBlocklist(
        user_id=user_id,
        username_snapshot="blocked_user",
        reason="Spam",
        is_blocked=True,
    )
    db.add(block)
    db.commit()
    return block

# ============================================================
# AUTH / RBAC
# ============================================================

def test_restore_rejects_admin_role(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        _seed_revoked_entitlement(db)
        app.dependency_overrides[get_current_admin] = lambda: admin
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body())
        assert response.status_code == 403
        assert "OWNER" in response.json()["detail"]
    finally:
        cleanup()


def test_revoke_rejects_admin_role(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        _seed_active_entitlement(db)
        app.dependency_overrides[get_current_admin] = lambda: admin
        path = "/api/v1/payment/memberships/1001/packages/51/revoke"
        response = client.post(path, json=revoke_body())
        assert response.status_code == 403
    finally:
        cleanup()


# ============================================================
# NOT FOUND / NOTHING TO ACT ON
# ============================================================


def test_restore_returns_404_when_package_not_found(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        path = "/api/v1/payment/memberships/1001/packages/9999/restore"
        response = client.post(path, json=restore_body())
        assert response.status_code == 404
        assert "Paket" in response.json()["detail"]
    finally:
        cleanup()


def test_revoke_returns_404_when_package_not_found(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        path = "/api/v1/payment/memberships/1001/packages/9999/revoke"
        response = client.post(path, json=revoke_body())
        assert response.status_code == 404
    finally:
        cleanup()


def test_restore_returns_409_when_nothing_to_restore(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body())
        assert response.status_code == 409
        assert "Tidak ada" in response.json()["detail"]
    finally:
        cleanup()


def test_revoke_returns_409_when_nothing_to_revoke(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        path = "/api/v1/payment/memberships/1001/packages/51/revoke"
        response = client.post(path, json=revoke_body())
        assert response.status_code == 409
        assert "Tidak ada" in response.json()["detail"]
    finally:
        cleanup()

# ============================================================
# EXPIRY SAFETY
# ============================================================


def test_restore_blocks_expired_entitlement(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        expired_time = datetime.now(timezone.utc) - timedelta(days=1)
        _seed_revoked_entitlement(db, expires_at=expired_time)
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body())
        assert response.status_code == 409
        assert "kedaluwarsa" in response.json()["detail"]
        assert _count(db, TelegramAction) == 0
        assert _count(db, AuditLog) == 0
    finally:
        cleanup()


def test_restore_preserves_valid_expiry(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        future_time = datetime.now(timezone.utc) + timedelta(days=15)
        ent = _seed_revoked_entitlement(db, expires_at=future_time)
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body())
        assert response.status_code == 200, response.text
        persisted = db.get(VipEntitlement, ent.id)
        db.refresh(persisted)
        assert persisted.status == "active"
        assert persisted.expires_at is not None
        assert _utc_timestamp(persisted.expires_at) == pytest.approx(
            _utc_timestamp(future_time),
            abs=0.000001,
        )
    finally:
        cleanup()


def test_restore_preserves_lifetime_expiry(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db, duration_days=None)
        ent = _seed_revoked_entitlement(db, expires_at=None)
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body())
        assert response.status_code == 200, response.text
        persisted = db.get(VipEntitlement, ent.id)
        assert persisted.status == "active"
        assert persisted.expires_at is None
    finally:
        cleanup()

# ============================================================
# CONFLICT
# ============================================================


def test_restore_blocks_when_active_entitlement_exists(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        _seed_active_entitlement(db)
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body())
        assert response.status_code == 409
    finally:
        cleanup()


def test_restore_blocks_when_active_member_link_exists(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        _seed_active_member_link(db)
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body())
        assert response.status_code == 409
    finally:
        cleanup()


# ============================================================
# BOTBLOCKLIST
# ============================================================


def test_restore_blocks_blocked_user(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        entitlement = _seed_revoked_entitlement(db)
        _seed_blocked_user(db, user_id=1001)
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body())
        assert response.status_code == 409
        assert "blocklist" in response.json()["detail"].lower()
        assert _count(db, TelegramAction) == 0
        assert _count(db, AuditLog) == 0
    finally:
        cleanup()


def test_restore_allows_unblocked_user(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        _seed_revoked_entitlement(db)
        _seed_blocked_user(db, user_id=9999)
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body())
        assert response.status_code == 200, response.text
    finally:
        cleanup()

# ============================================================
# GROUP_ID FAIL-CLOSED
# ============================================================


@pytest.mark.parametrize("group_id", [None, 0])
def test_restore_fails_when_group_id_missing(monkeypatch, group_id):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db, group_id=group_id)
        entitlement = _seed_revoked_entitlement(db)
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body())
        assert response.status_code == 409
        assert "group_id" in response.json()["detail"].lower()
        assert _count(db, TelegramAction) == 0
        assert _count(db, AuditLog) == 0
        db.refresh(entitlement)
        assert entitlement.status == "revoked"
        db.refresh(entitlement)
        assert entitlement.status == "revoked"
    finally:
        cleanup()


@pytest.mark.parametrize("group_id", [None, 0])
def test_revoke_fails_when_group_id_missing(monkeypatch, group_id):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db, group_id=group_id)
        entitlement = _seed_active_entitlement(db)
        path = "/api/v1/payment/memberships/1001/packages/51/revoke"
        response = client.post(path, json=revoke_body())
        assert response.status_code == 409
        assert "group_id" in response.json()["detail"].lower()
        assert _count(db, TelegramAction) == 0
        assert _count(db, AuditLog) == 0
        db.refresh(entitlement)
        assert entitlement.status == "active"
    finally:
        cleanup()


# ============================================================
# REASON VALIDATION
# ============================================================


@pytest.mark.parametrize("reason", ["", "   ", "\t"])
def test_restore_rejects_whitespace_only_reason(monkeypatch, reason):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body(reason=reason))
        assert response.status_code == 422
    finally:
        cleanup()


@pytest.mark.parametrize("reason", ["", "   ", "\t"])
def test_revoke_rejects_whitespace_only_reason(monkeypatch, reason):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        path = "/api/v1/payment/memberships/1001/packages/51/revoke"
        response = client.post(path, json=revoke_body(reason=reason))
        assert response.status_code == 422
    finally:
        cleanup()


def test_restore_rejects_short_reason(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body(reason="ab"))
        assert response.status_code == 422
    finally:
        cleanup()


# ============================================================
# PAYMENT / PROMO ISOLATION
# ============================================================


def test_restore_does_not_create_transaction(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        _seed_revoked_entitlement(db)
        transaction = PaymentTransaction(
            id=61,
            user_id=1001,
            package_type="vip",
            package_label="Existing transaction",
            harga_bayar=149000,
            status="approved",
            transaction_code="B07-TX-RESTORE",
        )
        item = TransactionItem(
            id=62,
            transaction_code="B07-TX-RESTORE",
            package_id=51,
            package_name_snapshot="VIP 30 Days",
            package_price_snapshot=149000,
        )
        db.add_all([transaction, item])
        db.commit()
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body())
        assert response.status_code == 200, response.text
        assert _count(db, PaymentTransaction) == 1
        assert _count(db, TransactionItem) == 1
        db.refresh(transaction)
        db.refresh(item)
        assert transaction.status == "approved"
        assert transaction.harga_bayar == 149000
        assert item.package_id == 51
        assert item.package_price_snapshot == 149000
    finally:
        cleanup()


def test_restore_does_not_mutate_promo(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        _seed_revoked_entitlement(db)
        promo = Promo(kode="B07PROMO", kuota=10, terpakai=3, type="fixed", harga=10000)
        reservation = PromoReservation(
            transaction_code="B07-PROMO-RESTORE",
            promo_code="B07PROMO",
            user_id=1001,
            status="reserved",
        )
        db.add_all([promo, reservation])
        db.commit()
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body())
        assert response.status_code == 200, response.text
        persisted_promo = db.get(Promo, "B07PROMO")
        assert persisted_promo.terpakai == 3
        assert persisted_promo.kuota == 10
        assert _count(db, PromoReservation) == 1
        db.refresh(reservation)
        assert reservation.status == "reserved"
    finally:
        cleanup()


def test_revoke_does_not_create_transaction(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        _seed_active_entitlement(db)
        transaction = PaymentTransaction(
            id=63,
            user_id=1001,
            package_type="vip",
            package_label="Existing transaction",
            harga_bayar=149000,
            status="approved",
            transaction_code="B07-TX-REVOKE",
        )
        item = TransactionItem(
            id=64,
            transaction_code="B07-TX-REVOKE",
            package_id=51,
            package_name_snapshot="VIP 30 Days",
            package_price_snapshot=149000,
        )
        db.add_all([transaction, item])
        db.commit()
        path = "/api/v1/payment/memberships/1001/packages/51/revoke"
        response = client.post(path, json=revoke_body())
        assert response.status_code == 200, response.text
        assert _count(db, PaymentTransaction) == 1
        assert _count(db, TransactionItem) == 1
        db.refresh(transaction)
        db.refresh(item)
        assert transaction.status == "approved"
        assert transaction.harga_bayar == 149000
        assert item.package_id == 51
        assert item.package_price_snapshot == 149000
    finally:
        cleanup()


def test_revoke_does_not_mutate_promo_or_reservation(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        _seed_active_entitlement(db)
        promo = Promo(
            kode="B07PROMO",
            kuota=10,
            terpakai=3,
            type="fixed",
            harga=10000,
        )
        reservation = PromoReservation(
            transaction_code="B07-PROMO-REVOKE",
            promo_code="B07PROMO",
            user_id=1001,
            status="reserved",
        )
        db.add_all([promo, reservation])
        db.commit()

        path = "/api/v1/payment/memberships/1001/packages/51/revoke"
        response = client.post(path, json=revoke_body())

        assert response.status_code == 200, response.text
        db.refresh(promo)
        db.refresh(reservation)
        assert promo.kuota == 10
        assert promo.terpakai == 3
        assert reservation.status == "reserved"
        assert _count(db, PromoReservation) == 1
    finally:
        cleanup()

# ============================================================
# OUTBOX
# ============================================================


def test_restore_enqueues_one_telegram_action(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        _seed_revoked_entitlement(db)
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body())
        assert response.status_code == 200, response.text
        assert _count(db, TelegramAction) == 1
        action = db.scalars(select(TelegramAction)).first()
        assert action.action_type == "membership_restore"
        assert action.bot_key == "payment"
        assert action.user_id == 1001
        assert action.package_id == 51
        assert action.membership_action == "restore"
        assert action.status == "planned"
        assert action.created_by == 7
        audit = db.scalars(select(AuditLog)).first()
        assert audit.action == "payment.membership.restore"
        assert audit.admin_user_id == 7
        assert audit.resource_id == "1001:51"
        assert audit.details["telegram_action_id"] == action.id
        assert audit.details["telegram_action_performed"] is False
    finally:
        cleanup()


def test_revoke_enqueues_one_telegram_action(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        _seed_active_entitlement(db)
        path = "/api/v1/payment/memberships/1001/packages/51/revoke"
        response = client.post(path, json=revoke_body())
        assert response.status_code == 200, response.text
        assert _count(db, TelegramAction) == 1
        action = db.scalars(select(TelegramAction)).first()
        assert action.action_type == "membership_revoke"
        assert action.bot_key == "payment"
        assert action.status == "planned"
        audit = db.scalars(select(AuditLog)).first()
        assert audit.action == "payment.membership.revoke"
        assert audit.admin_user_id == 7
        assert audit.resource_id == "1001:51"
        assert audit.details["telegram_action_id"] == action.id
        assert audit.details["telegram_action_performed"] is False
    finally:
        cleanup()


def test_restore_does_not_call_telegram_directly(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        _seed_revoked_entitlement(db)
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body())
        assert response.status_code == 200, response.text
        action = db.scalars(select(TelegramAction)).first()
        assert action.status == "planned"
        assert action.processed_at is None
    finally:
        cleanup()


def test_restore_changes_deleted_member_link_to_active(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        member_link = _seed_inactive_member_link(db)

        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body())

        assert response.status_code == 200, response.text
        db.refresh(member_link)
        assert member_link.status == "Aktif"
        assert response.json()["data"]["member_link_ids"] == [44]
        assert response.json()["data"]["member_links_restored"] == 1
        assert _count(db, TelegramAction) == 1
    finally:
        cleanup()


def test_revoke_changes_active_member_link_to_deleted(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        member_link = _seed_active_member_link(db)

        path = "/api/v1/payment/memberships/1001/packages/51/revoke"
        response = client.post(path, json=revoke_body())

        assert response.status_code == 200, response.text
        db.refresh(member_link)
        assert member_link.status == "Dihapus"
        assert response.json()["data"]["member_link_ids"] == [45]
        assert response.json()["data"]["member_links_deactivated"] == 1
        assert _count(db, TelegramAction) == 1
    finally:
        cleanup()


# ============================================================
# IDEMPOTENCY
# ============================================================


def test_restore_idempotent_no_duplicate_action(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        _seed_revoked_entitlement(db)
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response1 = client.post(path, json=restore_body())
        assert response1.status_code == 200, response1.text
        db.expire_all()
        response2 = client.post(path, json=restore_body())
        assert response2.status_code == 409
        assert _count(db, TelegramAction) == 1
        assert _count(db, VipEntitlement) == 1
    finally:
        cleanup()


def test_revoke_idempotent_no_duplicate_action(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        _seed_active_entitlement(db)
        path = "/api/v1/payment/memberships/1001/packages/51/revoke"
        response1 = client.post(path, json=revoke_body())
        assert response1.status_code == 200, response1.text
        db.expire_all()
        response2 = client.post(path, json=revoke_body())
        assert response2.status_code == 409
        assert _count(db, TelegramAction) == 1
        assert _count(db, VipEntitlement) == 1
    finally:
        cleanup()

# ============================================================
# USER / PACKAGE ISOLATION
# ============================================================


def test_restore_wrong_user_package_combination(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db, user_id=1001)
        _seed_user(db, user_id=1002)
        _seed_package(db, package_id=51)
        _seed_package(db, package_id=52)
        ent = VipEntitlement(
            id=13, user_id=1002, package_id=52,
            status="revoked", source="transaction",
        )
        db.add(ent)
        db.commit()
        path = "/api/v1/payment/memberships/1001/packages/51/restore"
        response = client.post(path, json=restore_body())
        assert response.status_code == 409
    finally:
        cleanup()


def test_revoke_wrong_user_package_combination(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db, user_id=1001)
        _seed_user(db, user_id=1002)
        _seed_package(db, package_id=51)
        _seed_package(db, package_id=52)
        ent = VipEntitlement(
            id=14, user_id=1002, package_id=52,
            status="active", source="transaction",
        )
        db.add(ent)
        db.commit()
        path = "/api/v1/payment/memberships/1001/packages/51/revoke"
        response = client.post(path, json=revoke_body())
        assert response.status_code == 409
    finally:
        cleanup()


def test_revoke_preserves_expiry(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_user(db)
        _seed_package(db)
        future_time = datetime.now(timezone.utc) + timedelta(days=30)
        ent = _seed_active_entitlement(db, expires_at=future_time)
        original_expiry = _utc_timestamp(ent.expires_at)
        path = "/api/v1/payment/memberships/1001/packages/51/revoke"
        response = client.post(path, json=revoke_body())
        assert response.status_code == 200, response.text
        db.refresh(ent)
        assert ent.expires_at is not None
        assert _utc_timestamp(ent.expires_at) == pytest.approx(
            original_expiry,
            abs=0.000001,
        )
    finally:
        cleanup()
