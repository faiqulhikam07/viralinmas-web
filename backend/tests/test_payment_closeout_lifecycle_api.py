"""B14 â€” package/channel lifecycle API tests under V1 policy."""

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import JSON, MetaData, create_engine, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from unittest.mock import Mock

from app.auth.password import hash_password
from app.auth.rbac import require_owner
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminLoginAttempt,
    AdminRole,
    AdminUser,
    AuditLog,
    BroadcastJob,
    ManualClaim,
    MemberLink,
    PaymentChannel,
    PaymentChannelPurpose,
    PaymentChannelStatus,
    PaymentTransaction,
    PaymentUser,
    PersonalInviteLink,
    TelegramAction,
    TelegramChannelAccessType,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)


MODELS = (
    AdminUser,
    AdminLoginAttempt,
    AuditLog,
    BroadcastJob,
    ManualClaim,
    MemberLink,
    PaymentChannel,
    PaymentTransaction,
    PaymentUser,
    PersonalInviteLink,
    TelegramAction,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)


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
                if column.server_default is not None:
                    column.server_default = None
            elif column.primary_key and column.type.__class__.__name__ == "BigInteger":
                from sqlalchemy import Integer as SaInteger
                column.type = SaInteger()
    metadata.create_all(engine)

    network_request = Mock(side_effect=AssertionError("HTTP network forbidden"))
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", network_request)

    previous_overrides = app.dependency_overrides.copy()
    db = Session(engine, expire_on_commit=False)
    owner = AdminUser(
        id=1, username="b14-owner", password_hash=hash_password(OWNER_PASSWORD),
        role=AdminRole.OWNER, is_active=True,
    )
    admin = AdminUser(
        id=2, username="b14-admin", password_hash="fake",
        role=AdminRole.ADMIN, is_active=True,
    )
    db.add_all([owner, admin])
    db.commit()

    def override_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[require_owner] = lambda: owner
    return db, owner, admin, previous_overrides


@pytest.fixture
def test_env(monkeypatch):
    db, owner, admin, previous_overrides = _create_test_env(monkeypatch)
    client = TestClient(app, raise_server_exceptions=False)
    yield client, db, owner, admin
    app.dependency_overrides = previous_overrides


OWNER_PASSWORD = "SyntheticCloseoutOwner12345!"


def _make_package(db: Session) -> VipPackage:
    package = VipPackage(
        nama="B14 API Package",
        harga=50000,
        duration_days=30,
        group_id=-1004444444444,
        link="https://t.me/b14api",
        is_visible=1,
    )
    db.add(package)
    db.commit()
    db.refresh(package)
    return package


def _make_channel(db: Session) -> PaymentChannel:
    channel = PaymentChannel(
        name="B14 API Channel",
        purpose=PaymentChannelPurpose.CONNECTED,
        access_type=TelegramChannelAccessType.PRIVATE,
        chat_id=-1005555555555,
        username=None,
        link="https://t.me/+b14api",
        status=PaymentChannelStatus.ACTIVE,
    )
    db.add(channel)
    db.commit()
    db.refresh(channel)
    return channel


def _audit_count(db: Session, action: str) -> int:
    db.rollback()
    return int(
        db.scalar(
            select(func.count())
            .select_from(AuditLog)
            .where(AuditLog.action == action)
        )
        or 0
    )


def test_package_lifecycle_retire_reactivate_idempotent(test_env):
    client, db, owner, admin = test_env
    package = _make_package(db)

    response = client.post(
        f"/api/v1/payment/packages/{package.id}/lifecycle",
        json={"owner_password": OWNER_PASSWORD, "retired": True, "reason": "B14 retire", "confirmation": "RETIRE"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["retired"] is True
    assert response.json()["meta"]["changed"] is True

    response = client.post(
        f"/api/v1/payment/packages/{package.id}/lifecycle",
        json={"owner_password": OWNER_PASSWORD, "retired": True, "reason": "B14 retire", "confirmation": "RETIRE"},
    )
    assert response.status_code == 200
    assert response.json()["meta"]["changed"] is False

    response = client.post(
        f"/api/v1/payment/packages/{package.id}/lifecycle",
        json={"owner_password": OWNER_PASSWORD, "retired": False, "reason": "B14 reactivate", "confirmation": "RETIRE"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["retired"] is False
    assert _audit_count(db, "payment.package.retire") == 1
    assert _audit_count(db, "payment.package.reactivate") == 1


def test_package_lifecycle_wrong_confirmation_rejected(test_env):
    client, db, owner, admin = test_env
    package = _make_package(db)
    response = client.post(
        f"/api/v1/payment/packages/{package.id}/lifecycle",
        json={"owner_password": OWNER_PASSWORD, "retired": True, "reason": "B14 retire", "confirmation": "WRONG"},
    )
    assert response.status_code == 422


def test_package_lifecycle_missing_returns_404(test_env):
    client, db, owner, admin = test_env
    response = client.post(
        "/api/v1/payment/packages/99999/lifecycle",
        json={"owner_password": OWNER_PASSWORD, "retired": True, "reason": "B14 retire", "confirmation": "RETIRE"},
    )
    assert response.status_code == 404


def test_package_retire_with_in_flight_transaction_succeeds(test_env):
    client, db, owner, admin = test_env
    package = _make_package(db)
    db.add(
        PaymentTransaction(
            user_id=1, package_type="single", package_label=package.nama,
            harga_bayar=50000, status="pending", transaction_code="B14-API-1",
            source="manual_owner",
        )
    )
    db.flush()
    db.add(
        TransactionItem(
            transaction_code="B14-API-1", package_id=int(package.id),
            package_name_snapshot=str(package.nama), package_price_snapshot=50000,
        )
    )
    db.commit()

    response = client.post(
        f"/api/v1/payment/packages/{package.id}/lifecycle",
        json={"owner_password": OWNER_PASSWORD, "retired": True, "reason": "B14 retire", "confirmation": "RETIRE"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["retired"] is True


def test_package_generic_patch_visibility_rejected(test_env):
    client, db, owner, admin = test_env
    package = _make_package(db)
    response = client.patch(
        f"/api/v1/payment/packages/{package.id}",
        json={"owner_password": OWNER_PASSWORD, "is_visible": 0},
    )
    assert response.status_code == 409
    db.rollback()
    assert int(db.get(VipPackage, package.id).is_visible or 0) == 1


def test_package_reactivate_malformed_rejected(test_env):
    client, db, owner, admin = test_env
    package = _make_package(db)
    package.nama = "   "
    package.group_id = None
    package.link = None
    db.commit()
    client.post(
        f"/api/v1/payment/packages/{package.id}/lifecycle",
        json={"owner_password": OWNER_PASSWORD, "retired": True, "reason": "B14 retire", "confirmation": "RETIRE"},
    )
    response = client.post(
        f"/api/v1/payment/packages/{package.id}/lifecycle",
        json={"owner_password": OWNER_PASSWORD, "retired": False, "reason": "B14 reactivate", "confirmation": "RETIRE"},
    )
    assert response.status_code == 409


def test_package_visible_patch_blank_name_rejected_state_unchanged(test_env):
    client, db, owner, admin = test_env
    package = _make_package(db)
    package_id = int(package.id)
    old_nama = str(package.nama)

    response = client.patch(
        f"/api/v1/payment/packages/{package_id}",
        json={"owner_password": OWNER_PASSWORD, "nama": "   "},
    )
    assert response.status_code == 409
    db.rollback()
    fresh = db.get(VipPackage, package_id)
    assert fresh is not None
    assert fresh.nama == old_nama
    assert int(fresh.is_visible or 0) == 1

    response = client.patch(
        f"/api/v1/payment/packages/{package_id}",
        json={"owner_password": OWNER_PASSWORD, "link": None, "group_id": None},
    )
    assert response.status_code == 409
    db.rollback()
    fresh = db.get(VipPackage, package_id)
    assert fresh is not None
    assert (fresh.link or "").strip() != ""
    assert int(fresh.group_id or 0) == -1004444444444
    assert int(fresh.is_visible or 0) == 1


def test_package_visible_patch_single_delivery_leg_allowed(test_env):
    client, db, owner, admin = test_env
    package = _make_package(db)
    package_id = int(package.id)

    response = client.patch(
        f"/api/v1/payment/packages/{package_id}",
        json={"owner_password": OWNER_PASSWORD, "link": None},
    )
    assert response.status_code == 200
    db.rollback()
    fresh = db.get(VipPackage, package_id)
    assert fresh is not None
    assert fresh.link is None
    assert int(fresh.group_id or 0) == -1004444444444

    response = client.patch(
        f"/api/v1/payment/packages/{package_id}",
        json={"owner_password": OWNER_PASSWORD, "group_id": None, "link": "https://t.me/b14api"},
    )
    assert response.status_code == 200
    db.rollback()
    fresh = db.get(VipPackage, package_id)
    assert fresh is not None
    assert fresh.group_id is None
    assert (fresh.link or "").strip() == "https://t.me/b14api"

    response = client.patch(
        f"/api/v1/payment/packages/{package_id}",
        json={"owner_password": OWNER_PASSWORD, "harga": 60000},
    )
    assert response.status_code == 200
    db.rollback()
    assert db.get(VipPackage, package_id).harga == 60000


def test_package_visible_patch_admin_role_forbidden(test_env):
    from app.auth.session import (
        get_current_admin as real_get_current_admin,
    )

    client, db, owner, admin = test_env
    package = _make_package(db)
    app.dependency_overrides.pop(require_owner, None)
    app.dependency_overrides[real_get_current_admin] = lambda: admin

    response = client.patch(
        f"/api/v1/payment/packages/{package.id}",
        json={"owner_password": OWNER_PASSWORD, "nama": "Admin Edit Attempt"},
    )
    assert response.status_code == 403

    app.dependency_overrides[real_get_current_admin] = real_get_current_admin


def test_package_delete_always_409(test_env):
    client, db, owner, admin = test_env
    package = _make_package(db)
    db.add(
        TransactionItem(
            transaction_code="B14-API-DEL-1", package_id=int(package.id),
            package_name_snapshot="B14 API Package", package_price_snapshot=50000,
        )
    )
    db.commit()

    response = client.request(
        "DELETE",
        f"/api/v1/payment/packages/{package.id}",
        json={"owner_password": OWNER_PASSWORD, "reason": "B14 delete attempt", "confirmation": "HAPUS"},
    )
    assert response.status_code == 409
    assert "Hard delete dinonaktifkan" in response.json()["detail"]
    db.rollback()
    assert db.get(VipPackage, package.id) is not None


def test_package_delete_unused_still_409(test_env):
    client, db, owner, admin = test_env
    package = _make_package(db)
    package_id = int(package.id)

    response = client.request(
        "DELETE",
        f"/api/v1/payment/packages/{package_id}",
        json={"owner_password": OWNER_PASSWORD, "reason": "B14 unused delete", "confirmation": "HAPUS"},
    )
    assert response.status_code == 409
    db.rollback()
    assert db.get(VipPackage, package_id) is not None
    assert _audit_count(db, "payment.package.delete") == 0


def test_package_lifecycle_admin_forbidden(test_env):
    client, db, owner, admin = test_env
    package = _make_package(db)
    app.dependency_overrides.pop(require_owner, None)

    response = client.post(
        f"/api/v1/payment/packages/{package.id}/lifecycle",
        json={"owner_password": OWNER_PASSWORD, "retired": True, "reason": "B14 retire", "confirmation": "RETIRE"},
    )
    assert response.status_code == 401

    response = client.request(
        "DELETE",
        f"/api/v1/payment/packages/{package.id}",
        json={"owner_password": OWNER_PASSWORD, "reason": "B14 delete attempt", "confirmation": "HAPUS"},
    )
    assert response.status_code == 401


def test_channel_lifecycle_retire_reactivate(test_env):
    client, db, owner, admin = test_env
    channel = _make_channel(db)

    response = client.post(
        f"/api/v1/payment/channels/{channel.id}/lifecycle",
        json={"owner_password": OWNER_PASSWORD, "retired": True, "reason": "B14 retire", "confirmation": "CHANNEL"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["retired"] is True
    assert response.json()["data"]["status"] == "inactive"

    response = client.post(
        f"/api/v1/payment/channels/{channel.id}/lifecycle",
        json={"owner_password": OWNER_PASSWORD, "retired": False, "reason": "B14 reactivate", "confirmation": "CHANNEL"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["retired"] is False
    assert _audit_count(db, "payment.channel.retire") == 1
    assert _audit_count(db, "payment.channel.reactivate") == 1


def test_channel_retire_blocked_with_bound_package(test_env):
    client, db, owner, admin = test_env
    channel = _make_channel(db)
    db.add(
        VipPackage(
            nama="Bound", harga=10000, group_id=-1005555555555, is_visible=1,
        )
    )
    db.commit()

    response = client.post(
        f"/api/v1/payment/channels/{channel.id}/lifecycle",
        json={"owner_password": OWNER_PASSWORD, "retired": True, "reason": "B14 retire", "confirmation": "CHANNEL"},
    )
    assert response.status_code == 409


def test_channel_delete_always_409(test_env):
    client, db, owner, admin = test_env
    channel = _make_channel(db)
    channel_id = int(channel.id)

    response = client.request(
        "DELETE",
        f"/api/v1/payment/channels/{channel_id}",
        json={"owner_password": OWNER_PASSWORD, "reason": "B14 unused delete", "confirmation": "HAPUS"},
    )
    assert response.status_code == 409
    assert "Hard delete dinonaktifkan" in response.json()["detail"]
    db.rollback()
    assert db.get(PaymentChannel, channel_id) is not None
    assert _audit_count(db, "payment.channel.delete") == 0


def test_channel_identity_change_blocked_with_binding(test_env):
    client, db, owner, admin = test_env
    channel = _make_channel(db)
    db.add(
        VipPackage(
            nama="Bound", harga=10000, group_id=-1005555555555, is_visible=1,
        )
    )
    db.commit()

    response = client.put(
        f"/api/v1/payment/channels/{channel.id}",
        json={
            "owner_password": OWNER_PASSWORD,
            "name": channel.name, "purpose": "connected", "access_type": "private",
            "chat_id": -1006666666666, "username": None, "link": None,
            "reason": "unsafe identity change", "confirmation": "CHANNEL",
        },
    )
    assert response.status_code == 409


def test_channel_lifecycle_admin_forbidden(test_env):
    client, db, owner, admin = test_env
    channel = _make_channel(db)
    app.dependency_overrides.pop(require_owner, None)

    response = client.post(
        f"/api/v1/payment/channels/{channel.id}/lifecycle",
        json={"owner_password": OWNER_PASSWORD, "retired": True, "reason": "B14 retire", "confirmation": "CHANNEL"},
    )
    assert response.status_code == 401

    response = client.request(
        "DELETE",
        f"/api/v1/payment/channels/{channel.id}",
        json={"owner_password": OWNER_PASSWORD, "reason": "B14 delete attempt", "confirmation": "HAPUS"},
    )
    assert response.status_code == 401


def test_package_lifecycle_admin_role_forbidden(test_env):
    from app.auth.session import (
        get_current_admin as real_get_current_admin,
    )

    client, db, owner, admin = test_env
    package = _make_package(db)
    app.dependency_overrides.pop(require_owner, None)
    app.dependency_overrides[real_get_current_admin] = lambda: admin

    response = client.post(
        f"/api/v1/payment/packages/{package.id}/lifecycle",
        json={"owner_password": OWNER_PASSWORD, "retired": True, "reason": "B14 retire", "confirmation": "RETIRE"},
    )
    assert response.status_code == 403

    response = client.request(
        "DELETE",
        f"/api/v1/payment/packages/{package.id}",
        json={"owner_password": OWNER_PASSWORD, "reason": "B14 delete attempt", "confirmation": "HAPUS"},
    )
    assert response.status_code == 403

    app.dependency_overrides[real_get_current_admin] = real_get_current_admin


def test_channel_lifecycle_admin_role_forbidden(test_env):
    from app.auth.session import (
        get_current_admin as real_get_current_admin,
    )

    client, db, owner, admin = test_env
    channel = _make_channel(db)
    app.dependency_overrides.pop(require_owner, None)
    app.dependency_overrides[real_get_current_admin] = lambda: admin

    response = client.post(
        f"/api/v1/payment/channels/{channel.id}/lifecycle",
        json={"owner_password": OWNER_PASSWORD, "retired": True, "reason": "B14 retire", "confirmation": "CHANNEL"},
    )
    assert response.status_code == 403

    app.dependency_overrides[real_get_current_admin] = real_get_current_admin
