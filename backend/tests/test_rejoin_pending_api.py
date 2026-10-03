"""B07C rejoin pending API tests."""

from datetime import datetime, timezone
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
    AdminLoginAttempt, AdminRole, AdminUser, AuditLog, BotBlocklist,
    PersonalInviteLink, RejoinPending, TelegramAction,
    VipEntitlement, VipPackage,
)
from app.services.telegram_api_client import TelegramApiClient


MODELS = (
    AdminUser, VipPackage, RejoinPending, PersonalInviteLink,
    VipEntitlement, BotBlocklist, TelegramAction, AuditLog,
    AdminLoginAttempt,
)


OWNER_PASSWORD = "SyntheticOwnerReauth12345!"
OWNER_PASSWORD_HASH = hash_password(OWNER_PASSWORD)


OWNER_ID = 907
ADMIN_ID = 908
USER_ID = 90701
PACKAGE_ID = 9071
GROUP_ID = -10090701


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
        side_effect=AssertionError("Telegram calls forbidden in B07C API tests")
    )
    network_request = Mock(side_effect=AssertionError("HTTP network forbidden"))
    monkeypatch.setattr(TelegramApiClient, "_request", telegram_request)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", network_request)

    previous_overrides = app.dependency_overrides.copy()
    db = Session(engine, expire_on_commit=False)
    owner = AdminUser(
        id=OWNER_ID, username="b07c-owner", password_hash=OWNER_PASSWORD_HASH,
        role=AdminRole.OWNER, is_active=True,
    )
    admin = AdminUser(
        id=ADMIN_ID, username="b07c-admin", password_hash="fake",
        role=AdminRole.ADMIN, is_active=True,
    )
    package = VipPackage(
        id=PACKAGE_ID, nama="B07C Package", harga=1000,
        duration_days=30, group_id=GROUP_ID, is_visible=1,
    )
    db.add_all([owner, admin, package])
    db.commit()

    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_admin] = lambda: owner
    client = TestClient(app)

    def cleanup():
        db.close()
        app.dependency_overrides = previous_overrides

    return client, db, owner, admin, cleanup


def _seed_rejoin(db, user_id=USER_ID, status="pending", package_id=PACKAGE_ID):
    record = RejoinPending(
        user_id=user_id,
        data={
            "package_id": package_id,
            "status": status,
            "reason": "mau balik",
            "requested_at": "2026-09-10T10:00:00Z",
        },
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def _seed_entitlement(db, user_id=USER_ID, package_id=PACKAGE_ID, status="active", expires_at=None):
    ent = VipEntitlement(
        user_id=user_id, package_id=package_id,
        status=status, source="transaction",
        expires_at=expires_at,
    )
    db.add(ent)
    db.commit()
    db.refresh(ent)
    return ent


def _count(db, model):
    return int(db.scalar(select(func.count()).select_from(model)) or 0)


# --- READ tests ---


def test_owner_list_pending_success(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db)
        response = client.get("/api/v1/payment/rejoin/pending")
        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        assert body["data"]["total"] == 1
        assert body["data"]["items"][0]["user_id"] == USER_ID
    finally:
        cleanup()


def test_owner_list_all_with_status_filter(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db, user_id=100, status="pending")
        _seed_rejoin(db, user_id=101, status="approved")
        response = client.get("/api/v1/payment/rejoin/all?status=pending")
        assert response.status_code == 200
        body = response.json()
        assert body["data"]["total"] == 1
        assert body["data"]["items"][0]["user_id"] == 100
    finally:
        cleanup()


def test_owner_list_all_no_filter(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db, user_id=200, status="pending")
        _seed_rejoin(db, user_id=201, status="rejected")
        response = client.get("/api/v1/payment/rejoin/all")
        assert response.status_code == 200
        assert response.json()["data"]["total"] == 2
    finally:
        cleanup()


def test_owner_detail_success(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db)
        _seed_entitlement(db)
        response = client.get(f"/api/v1/payment/rejoin/{USER_ID}")
        assert response.status_code == 200
        body = response.json()
        assert body["data"]["user_id"] == USER_ID
        assert body["data"]["can_approve"] is True
        assert body["data"]["can_reject"] is True
    finally:
        cleanup()


def test_owner_detail_404(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        response = client.get("/api/v1/payment/rejoin/99999")
        assert response.status_code == 404
    finally:
        cleanup()


def test_admin_rejected_on_list(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        app.dependency_overrides[get_current_admin] = lambda: admin
        response = client.get("/api/v1/payment/rejoin/pending")
        assert response.status_code == 403
    finally:
        cleanup()


def test_admin_rejected_on_detail(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        app.dependency_overrides[get_current_admin] = lambda: admin
        response = client.get(f"/api/v1/payment/rejoin/{USER_ID}")
        assert response.status_code == 403
    finally:
        cleanup()


# --- APPROVE tests ---


def test_approve_happy_path(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db)
        _seed_entitlement(db)
        response = client.post(
            f"/api/v1/payment/rejoin/{USER_ID}/approve",
            json={"confirmation": "APPROVE", "owner_password": OWNER_PASSWORD},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["data"]["decision"] == "approve"
        assert body["data"]["status"] == "approved"
        assert body["data"]["telegram_action_id"] is not None

        audit = db.scalar(
            select(AuditLog).where(AuditLog.action == "payment.rejoin.approve")
        )
        assert audit is not None
        assert audit.admin_user_id == OWNER_ID
        assert str(USER_ID) in str(audit.resource_id)
    finally:
        cleanup()


def test_approve_no_placeholder_link(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db)
        _seed_entitlement(db)
        response = client.post(
            f"/api/v1/payment/rejoin/{USER_ID}/approve",
            json={"confirmation": "APPROVE", "owner_password": OWNER_PASSWORD},
        )
        assert response.status_code == 200

        invites = list(db.scalars(
            select(PersonalInviteLink).where(
                PersonalInviteLink.user_id == USER_ID,
            )
        ).all())
        for invite in invites:
            assert not invite.invite_link.startswith("rejoin-pending-"), \
                f"Placeholder link不应被 persist: {invite.invite_link}"
    finally:
        cleanup()


def test_approve_404(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        response = client.post(
            "/api/v1/payment/rejoin/99999/approve",
            json={"confirmation": "APPROVE", "owner_password": OWNER_PASSWORD},
        )
        assert response.status_code == 404
    finally:
        cleanup()


def test_approve_already_approved_conflict(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db, status="approved")
        _seed_entitlement(db)
        response = client.post(
            f"/api/v1/payment/rejoin/{USER_ID}/approve",
            json={"confirmation": "APPROVE", "owner_password": OWNER_PASSWORD},
        )
        assert response.status_code == 409
    finally:
        cleanup()


def test_approve_blocked_user_conflict(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db)
        _seed_entitlement(db)
        db.add(BotBlocklist(
            user_id=USER_ID, reason="test block",
            is_blocked=True, blocked_by=OWNER_ID,
        ))
        db.commit()
        response = client.post(
            f"/api/v1/payment/rejoin/{USER_ID}/approve",
            json={"confirmation": "APPROVE", "owner_password": OWNER_PASSWORD},
        )
        assert response.status_code == 409
    finally:
        cleanup()


def test_approve_no_entitlement_conflict(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db)
        response = client.post(
            f"/api/v1/payment/rejoin/{USER_ID}/approve",
            json={"confirmation": "APPROVE", "owner_password": OWNER_PASSWORD},
        )
        assert response.status_code == 409
    finally:
        cleanup()


def test_approve_expired_entitlement_conflict(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db)
        _seed_entitlement(db, expires_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
        response = client.post(
            f"/api/v1/payment/rejoin/{USER_ID}/approve",
            json={"confirmation": "APPROVE", "owner_password": OWNER_PASSWORD},
        )
        assert response.status_code == 409
    finally:
        cleanup()


def test_approve_reuses_existing_valid_personal_invite(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db)
        _seed_entitlement(db)
        invite = PersonalInviteLink(
            user_id=USER_ID, package_id=PACKAGE_ID,
            chat_id=GROUP_ID, invite_link="https://t.me/+existing",
            creates_join_request=True, is_retired=False,
            created_by=OWNER_ID, source="payment",
        )
        db.add(invite)
        db.commit()
        db.refresh(invite)

        response = client.post(
            f"/api/v1/payment/rejoin/{USER_ID}/approve",
            json={"confirmation": "APPROVE", "owner_password": OWNER_PASSWORD},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["data"]["link_reused"] is True
        assert body["data"]["personal_invite_link_id"] == invite.id

        total_invites = _count(db, PersonalInviteLink)
        assert total_invites == 1
    finally:
        cleanup()


def test_approve_with_invalid_invite_not_reused(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db)
        _seed_entitlement(db)
        invite = PersonalInviteLink(
            user_id=USER_ID, package_id=PACKAGE_ID,
            chat_id=GROUP_ID, invite_link="invalid-link",
            creates_join_request=True, is_retired=False,
            created_by=OWNER_ID, source="payment",
        )
        db.add(invite)
        db.commit()

        response = client.post(
            f"/api/v1/payment/rejoin/{USER_ID}/approve",
            json={"confirmation": "APPROVE", "owner_password": OWNER_PASSWORD},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["data"]["link_reused"] is False
    finally:
        cleanup()


# --- REJECT tests ---


def test_reject_happy_path(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db)
        response = client.post(
            f"/api/v1/payment/rejoin/{USER_ID}/reject",
            json={"confirmation": "REJECT", "reason": "Tidak memenuhi syarat rejoin.", "owner_password": OWNER_PASSWORD},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["data"]["decision"] == "reject"
        assert body["data"]["status"] == "rejected"
        assert body["data"]["personal_invite_link_id"] is None

        audit = db.scalar(
            select(AuditLog).where(AuditLog.action == "payment.rejoin.reject")
        )
        assert audit is not None
        assert audit.admin_user_id == OWNER_ID
    finally:
        cleanup()


def test_reject_404(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        response = client.post(
            "/api/v1/payment/rejoin/99999/reject",
            json={"confirmation": "REJECT", "reason": "test alasan reject", "owner_password": OWNER_PASSWORD},
        )
        assert response.status_code == 404
    finally:
        cleanup()


def test_reject_after_approval_conflict(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db, status="approved")
        response = client.post(
            f"/api/v1/payment/rejoin/{USER_ID}/reject",
            json={"confirmation": "REJECT", "reason": "test alasan reject", "owner_password": OWNER_PASSWORD},
        )
        assert response.status_code == 409
    finally:
        cleanup()


def test_reject_no_invite_provisioned(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db)
        response = client.post(
            f"/api/v1/payment/rejoin/{USER_ID}/reject",
            json={"confirmation": "REJECT", "reason": "Tidak memenuhi syarat rejoin.", "owner_password": OWNER_PASSWORD},
        )
        assert response.status_code == 200
        invite_count = _count(db, PersonalInviteLink)
        assert invite_count == 0
    finally:
        cleanup()


def test_reject_no_promo_side_effects(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db)
        client.post(
            f"/api/v1/payment/rejoin/{USER_ID}/reject",
            json={"confirmation": "REJECT", "reason": "Tidak memenuhi syarat rejoin.", "owner_password": OWNER_PASSWORD},
        )
        tg_count = _count(db, TelegramAction)
        assert tg_count == 0
    finally:
        cleanup()


def test_admin_rejected_on_approve(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db)
        _seed_entitlement(db)
        app.dependency_overrides[get_current_admin] = lambda: admin
        response = client.post(
            f"/api/v1/payment/rejoin/{USER_ID}/approve",
            json={"confirmation": "APPROVE", "owner_password": OWNER_PASSWORD},
        )
        assert response.status_code == 403
    finally:
        cleanup()


def test_admin_rejected_on_reject(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db)
        app.dependency_overrides[get_current_admin] = lambda: admin
        response = client.post(
            f"/api/v1/payment/rejoin/{USER_ID}/reject",
            json={"confirmation": "REJECT", "reason": "test alasan reject", "owner_password": OWNER_PASSWORD},
        )
        assert response.status_code == 403
    finally:
        cleanup()


# --- IDEMPOTENCY tests ---


def test_duplicate_approve_returns_409(monkeypatch):
    client, db, owner, admin, cleanup = _create_test_env(monkeypatch)
    try:
        _seed_rejoin(db)
        _seed_entitlement(db)
        r1 = client.post(
            f"/api/v1/payment/rejoin/{USER_ID}/approve",
            json={"confirmation": "APPROVE", "owner_password": OWNER_PASSWORD},
        )
        assert r1.status_code == 200

        r2 = client.post(
            f"/api/v1/payment/rejoin/{USER_ID}/approve",
            json={"confirmation": "APPROVE", "owner_password": OWNER_PASSWORD},
        )
        assert r2.status_code == 409
    finally:
        cleanup()
