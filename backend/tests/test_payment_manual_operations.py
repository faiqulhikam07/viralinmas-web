"""B05 manual sale/claim API and canonical finalization regression tests."""

from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, Integer, JSON, MetaData, create_engine, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.v1.payment_manual_operations import router
from app.auth.password import hash_password
from app.auth.rbac import require_owner
from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminLoginAttempt,
    AdminRole,
    AdminUser,
    AuditLog,
    ManualClaim,
    PaymentTransaction,
    PaymentUser,
    Promo,
    PromoReservation,
    TelegramAction,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)
from app.services.payment_transaction_worker_service import (
    PaymentTransactionWorkerError,
    finalize_approval,
)
from app.services.telegram_api_client import TelegramApiClient


MODELS = (
    AdminUser,
    PaymentUser,
    VipPackage,
    PaymentTransaction,
    TransactionItem,
    ManualClaim,
    TelegramAction,
    AuditLog,
    Promo,
    PromoReservation,
    VipEntitlement,
    AdminLoginAttempt,
)


OWNER_PASSWORD = "SyntheticOwnerReauth12345!"
OWNER_PASSWORD_HASH = hash_password(OWNER_PASSWORD)


def sale_body(**changes):
    body = {
        "request_id": "b05-sale-0001",
        "user_id": 1001,
        "package_id": 51,
        "amount": 149000,
        "owner_note": "Pembayaran tunai terverifikasi",
        "owner_password": OWNER_PASSWORD,
    }
    body.update(changes)
    return body


def claim_body(**changes):
    body = {
        "request_id": "b05-claim-create-0001",
        "package_id": 51,
        "amount": 149000,
        "customer_note": "Claim untuk pembeli offline",
        "owner_password": OWNER_PASSWORD,
    }
    body.update(changes)
    return body


def redeem_body(**changes):
    body = {
        "request_id": "b05-claim-redeem-0001",
        "user_id": 1001,
        "owner_note": "Identitas Telegram telah diperiksa",
        "owner_password": OWNER_PASSWORD,
    }
    body.update(changes)
    return body


@pytest.fixture
def manual_api(monkeypatch):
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
        side_effect=AssertionError("Telegram calls forbidden in B05 API tests")
    )
    network_request = Mock(side_effect=AssertionError("HTTP network forbidden"))
    async_network_request = AsyncMock(
        side_effect=AssertionError("Async HTTP network forbidden")
    )
    monkeypatch.setattr(TelegramApiClient, "_request", telegram_request)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", network_request)
    monkeypatch.setattr(
        httpx.AsyncHTTPTransport,
        "handle_async_request",
        async_network_request,
    )

    previous_overrides = app.dependency_overrides.copy()
    with Session(engine, expire_on_commit=False) as db:
        owner = AdminUser(
            id=7,
            username="b05-owner",
            password_hash=OWNER_PASSWORD_HASH,
            role=AdminRole.OWNER,
            is_active=True,
        )
        admin = AdminUser(
            id=8,
            username="b05-admin",
            password_hash="fake",
            role=AdminRole.ADMIN,
            is_active=True,
        )
        db.add_all(
            [
                owner,
                admin,
                PaymentUser(user_id=1001, first_name="B05 User"),
                PaymentUser(user_id=1002, first_name="B05 Other"),
                VipPackage(
                    id=51,
                    nama="VIP 30 Days",
                    harga=149000,
                    duration_days=30,
                    link="https://t.me/+b05-static-test",
                    is_visible=1,
                ),
                Promo(
                    kode="B05SAFE",
                    kuota=10,
                    terpakai=3,
                    harga=1000,
                    persen=None,
                    type="fixed",
                    is_active=True,
                ),
            ]
        )
        db.commit()
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[get_current_admin] = lambda: owner
        try:
            with TestClient(app, raise_server_exceptions=False) as client:
                yield SimpleNamespace(
                    db=db,
                    engine=engine,
                    client=client,
                    owner=owner,
                    admin=admin,
                )
        finally:
            app.dependency_overrides.clear()
            app.dependency_overrides.update(previous_overrides)
            db.rollback()
            engine.dispose()
            telegram_request.assert_not_called()
            network_request.assert_not_called()
            async_network_request.assert_not_called()


def _count(db: Session, model) -> int:
    return int(db.scalar(select(func.count()).select_from(model)) or 0)


def _finalize_without_telegram(db: Session, action: TelegramAction) -> dict:
    transaction = db.get(
        PaymentTransaction,
        int(action.payload["transaction_id"]),
    )
    transaction.status = "processing"
    action.status = "processing"
    action.locked_by = "b05-test-worker"
    action.payload = {
        **deepcopy(action.payload),
        "delivery_checkpoint": {
            "recorded_at": "2026-09-12T00:00:00+00:00",
            "message_id": 9001,
            "chat_id": transaction.user_id,
        },
    }
    db.commit()
    return finalize_approval(
        db,
        action_id=action.id,
        worker_name="b05-test-worker",
    )


def test_all_b05_write_routes_require_owner():
    routes = [route for route in router.routes if isinstance(route, APIRoute)]
    assert {
        (route.path, frozenset(route.methods))
        for route in routes
    } == {
        ("/payment/manual-sales", frozenset({"POST"})),
        ("/payment/manual-claims", frozenset({"POST"})),
        (
            "/payment/manual-claims/{claim_code}/redeem",
            frozenset({"POST"}),
        ),
    }
    for route in routes:
        assert require_owner in {
            dependency.call for dependency in route.dependant.dependencies
        }


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/v1/payment/manual-sales", sale_body()),
        ("/api/v1/payment/manual-claims", claim_body()),
    ],
)
def test_manual_operations_reject_admin_without_mutation(manual_api, path, body):
    app.dependency_overrides[get_current_admin] = lambda: manual_api.admin
    response = manual_api.client.post(path, json=body)
    assert response.status_code == 403
    assert _count(manual_api.db, PaymentTransaction) == 0
    assert _count(manual_api.db, ManualClaim) == 0
    assert _count(manual_api.db, TelegramAction) == 0


def test_manual_sale_creates_one_canonical_transaction_and_replays(manual_api):
    first = manual_api.client.post(
        "/api/v1/payment/manual-sales",
        json=sale_body(),
    )
    assert first.status_code == 202, first.text
    data = first.json()["data"]
    assert data["replayed"] is False
    assert data["transaction"]["source"] == "manual_owner"
    assert data["transaction"]["status"] == "pending"
    assert data["transaction"]["promo_used"] is None
    assert data["action"]["action_type"] == "payment_transaction_approve"
    assert data["action"]["action_status"] == "planned"
    assert data["action"]["worker_ready"] is True
    assert data["action"]["execution_enabled"] is False
    assert first.json()["meta"]["telegram_api_called"] is False

    replay = manual_api.client.post(
        "/api/v1/payment/manual-sales",
        json=sale_body(),
    )
    assert replay.status_code == 202, replay.text
    assert replay.json()["data"]["replayed"] is True
    assert replay.json()["data"]["transaction"]["id"] == data["transaction"]["id"]
    assert replay.json()["data"]["action"]["action_id"] == data["action"]["action_id"]
    assert _count(manual_api.db, PaymentTransaction) == 1
    assert _count(manual_api.db, TransactionItem) == 1
    assert _count(manual_api.db, TelegramAction) == 1
    assert manual_api.db.get(Promo, "B05SAFE").terpakai == 3
    assert _count(manual_api.db, PromoReservation) == 0
    actions = set(manual_api.db.scalars(select(AuditLog.action)).all())
    assert "payment.manual_sale.queue" in actions
    assert "payment.transaction.approve.queue" in actions


@pytest.mark.parametrize(
    ("changes", "detail"),
    [
        ({"user_id": 999999}, "User Payment Bot tidak ditemukan"),
        ({"package_id": 999999}, "Paket VIP tidak ditemukan"),
    ],
)
def test_manual_sale_rejects_invalid_subject(manual_api, changes, detail):
    response = manual_api.client.post(
        "/api/v1/payment/manual-sales",
        json=sale_body(**changes),
    )
    assert response.status_code == 404
    assert detail in response.json()["detail"]
    assert _count(manual_api.db, PaymentTransaction) == 0


def test_manual_sale_rejects_active_transaction(manual_api):
    manual_api.db.add(
        PaymentTransaction(
            user_id=1001,
            transaction_code="EXISTING-ACTIVE",
            package_type="single",
            status="pending",
        )
    )
    manual_api.db.commit()
    response = manual_api.client.post(
        "/api/v1/payment/manual-sales",
        json=sale_body(request_id="b05-sale-active-0001"),
    )
    assert response.status_code == 409
    assert "transaksi aktif" in response.json()["detail"]
    assert _count(manual_api.db, PaymentTransaction) == 1


def test_manual_sale_finalization_grants_entitlement_exactly_once(manual_api):
    response = manual_api.client.post(
        "/api/v1/payment/manual-sales",
        json=sale_body(request_id="b05-sale-finalize-0001"),
    )
    action = manual_api.db.get(
        TelegramAction,
        response.json()["data"]["action"]["action_id"],
    )
    result = _finalize_without_telegram(manual_api.db, action)
    assert result["transaction_status"] == "approved"
    assert result["entitlement_count"] == 1
    assert result["promo_consumed"] is False
    entitlement = manual_api.db.scalars(select(VipEntitlement)).one()
    assert entitlement.source == "manual_owner"
    assert entitlement.source_ref == response.json()["data"]["transaction"]["transaction_code"]
    assert entitlement.expires_at is not None
    with pytest.raises(PaymentTransactionWorkerError):
        finalize_approval(
            manual_api.db,
            action_id=action.id,
            worker_name="b05-test-worker",
        )
    assert _count(manual_api.db, VipEntitlement) == 1
    assert manual_api.db.get(Promo, "B05SAFE").terpakai == 3


def test_manual_claim_create_and_replay_are_idempotent(manual_api):
    first = manual_api.client.post(
        "/api/v1/payment/manual-claims",
        json=claim_body(),
    )
    assert first.status_code == 201, first.text
    data = first.json()["data"]
    assert data["replayed"] is False
    assert data["claim"]["status"] == "pending"
    assert data["claim"]["claimed_user_id"] is None
    assert data["claim"]["transaction_code"] is None

    replay = manual_api.client.post(
        "/api/v1/payment/manual-claims",
        json=claim_body(),
    )
    assert replay.status_code == 201, replay.text
    assert replay.json()["data"]["replayed"] is True
    assert replay.json()["data"]["claim"]["claim_code"] == data["claim"]["claim_code"]
    assert _count(manual_api.db, ManualClaim) == 1
    assert manual_api.db.scalar(
        select(func.count()).select_from(AuditLog).where(
            AuditLog.action == "payment.manual_claim.create"
        )
    ) == 1


def test_manual_claim_redeem_creates_one_transaction_and_replays(manual_api):
    created = manual_api.client.post(
        "/api/v1/payment/manual-claims",
        json=claim_body(request_id="b05-claim-create-0002"),
    ).json()["data"]["claim"]
    path = f"/api/v1/payment/manual-claims/{created['claim_code']}/redeem"
    first = manual_api.client.post(path, json=redeem_body())
    assert first.status_code == 202, first.text
    data = first.json()["data"]
    assert data["replayed"] is False
    assert data["claim"]["status"] == "processing"
    assert data["claim"]["claimed_user_id"] == 1001
    assert data["claim"]["transaction_code"] == data["transaction"]["transaction_code"]
    assert data["transaction"]["source"] == "manual_owner"
    assert data["transaction"]["promo_used"] is None

    replay = manual_api.client.post(path, json=redeem_body())
    assert replay.status_code == 202, replay.text
    assert replay.json()["data"]["replayed"] is True
    assert _count(manual_api.db, PaymentTransaction) == 1
    assert _count(manual_api.db, TransactionItem) == 1
    assert _count(manual_api.db, TelegramAction) == 1
    actions = set(manual_api.db.scalars(select(AuditLog.action)).all())
    assert "payment.manual_claim.create" in actions
    assert "payment.manual_claim.queue" in actions


def test_manual_claim_redeem_handles_missing_invalid_and_wrong_user(manual_api):
    missing = manual_api.client.post(
        "/api/v1/payment/manual-claims/DOES-NOT-EXIST/redeem",
        json=redeem_body(),
    )
    assert missing.status_code == 404

    cancelled = ManualClaim(
        claim_code="B05-CANCELLED",
        package_id=51,
        package_name_snapshot="VIP 30 Days",
        amount=149000,
        owner_id=7,
        status="cancelled",
    )
    bound = ManualClaim(
        claim_code="B05-BOUND",
        package_id=51,
        package_name_snapshot="VIP 30 Days",
        amount=149000,
        owner_id=7,
        status="pending",
        claimed_user_id=1002,
    )
    manual_api.db.add_all([cancelled, bound])
    manual_api.db.commit()
    invalid = manual_api.client.post(
        "/api/v1/payment/manual-claims/B05-CANCELLED/redeem",
        json=redeem_body(),
    )
    wrong_user = manual_api.client.post(
        "/api/v1/payment/manual-claims/B05-BOUND/redeem",
        json=redeem_body(),
    )
    assert invalid.status_code == 409
    assert "dibatalkan" in invalid.json()["detail"]
    assert wrong_user.status_code == 409
    assert "user lain" in wrong_user.json()["detail"]
    assert _count(manual_api.db, PaymentTransaction) == 0


def test_manual_claim_completion_is_atomic_with_canonical_finalizer(manual_api):
    claim = manual_api.client.post(
        "/api/v1/payment/manual-claims",
        json=claim_body(request_id="b05-claim-create-finalize"),
    ).json()["data"]["claim"]
    path = f"/api/v1/payment/manual-claims/{claim['claim_code']}/redeem"
    response = manual_api.client.post(
        path,
        json=redeem_body(request_id="b05-claim-redeem-finalize"),
    )
    assert response.status_code == 202, response.text
    action = manual_api.db.get(
        TelegramAction,
        response.json()["data"]["action"]["action_id"],
    )
    result = _finalize_without_telegram(manual_api.db, action)
    assert result["entitlement_count"] == 1
    persisted_claim = manual_api.db.get(ManualClaim, claim["claim_code"])
    assert persisted_claim.status == "completed"
    assert _count(manual_api.db, VipEntitlement) == 1

    replay = manual_api.client.post(
        path,
        json=redeem_body(request_id="b05-claim-redeem-finalize"),
    )
    assert replay.status_code == 202, replay.text
    assert replay.json()["data"]["replayed"] is True
    assert replay.json()["data"]["claim"]["status"] == "completed"
    assert replay.json()["data"]["action"]["action_status"] == "completed"
    assert _count(manual_api.db, PaymentTransaction) == 1
    assert _count(manual_api.db, TelegramAction) == 1
    assert _count(manual_api.db, VipEntitlement) == 1
    assert manual_api.db.get(Promo, "B05SAFE").terpakai == 3
