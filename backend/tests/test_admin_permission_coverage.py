"""WEB-AUTH-05 complete ADMIN read-permission coverage."""

import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.rbac import require_admin_or_owner
from app.auth.session import get_current_admin
from app.db.session import get_db
from app.models import (
    BASELINE_ADMIN_PERMISSIONS,
    AdminPermission,
    AdminPermissionName,
    AdminRole,
    AdminUser,
)


ROUTE_CASES = [
    ("/api/v1/payment", AdminPermissionName.PAYMENT_READ),
    ("/api/v1/payment/users", AdminPermissionName.PAYMENT_READ),
    ("/api/v1/payment/support", AdminPermissionName.SUPPORT_READ),
    ("/api/v1/payment/support/1", AdminPermissionName.SUPPORT_READ),
    ("/api/v1/payment/transactions/1/decision-readiness", AdminPermissionName.TRANSACTIONS_READ),
    ("/api/v1/analytics/overview", AdminPermissionName.ANALYTICS_READ),
    ("/api/v1/dashboard/summary", AdminPermissionName.DASHBOARD_READ),
    ("/api/v1/operations/health/summary", AdminPermissionName.OPERATIONS_READ),
    ("/api/v1/bot-definitions", AdminPermissionName.BOT_DEFINITIONS_READ),
    ("/api/v1/bot-instances", AdminPermissionName.BOT_INSTANCES_READ),
    ("/api/v1/commerce/orders", AdminPermissionName.COMMERCE_READ),
    ("/api/v1/commerce/payments", AdminPermissionName.COMMERCE_READ),
    ("/api/v1/catalog/manage/products", AdminPermissionName.CATALOG_READ),
]


def _environment(role: AdminRole = AdminRole.ADMIN):
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    AdminUser.metadata.create_all(
        engine,
        tables=[AdminUser.__table__, AdminPermission.__table__],
    )
    db = Session(engine, expire_on_commit=False)
    user = AdminUser(
        id=12001,
        username="mapped-permission-user",
        password_hash="fake",
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()

    app = FastAPI()

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_admin] = lambda: user

    for index, (path, _) in enumerate(ROUTE_CASES):
        async def endpoint(current_admin: AdminUser = Depends(require_admin_or_owner)):
            return {"id": current_admin.id}

        app.add_api_route(path, endpoint, methods=["GET"], name=f"mapped-{index}")

    async def unknown(current_admin: AdminUser = Depends(require_admin_or_owner)):
        return {"id": current_admin.id}

    app.add_api_route("/api/v1/unmapped", unknown, methods=["GET"])
    return TestClient(app), db, user, engine


def _grant(db: Session, user: AdminUser, permission: AdminPermissionName) -> None:
    db.add(
        AdminPermission(
            admin_user_id=user.id,
            permission=permission.value,
        )
    )
    db.commit()


@pytest.mark.parametrize(("path", "permission"), ROUTE_CASES)
def test_admin_requires_exact_permission_for_each_legacy_read_route(path, permission):
    client, db, user, engine = _environment()
    try:
        denied = client.get(path)
        assert denied.status_code == 403

        wrong = (
            AdminPermissionName.AUDIT_READ
            if permission != AdminPermissionName.AUDIT_READ
            else AdminPermissionName.BOTS_READ
        )
        _grant(db, user, wrong)
        assert client.get(path).status_code == 403

        _grant(db, user, permission)
        allowed = client.get(path)
        assert allowed.status_code == 200
        assert allowed.json() == {"id": user.id}
    finally:
        db.close()
        engine.dispose()


def test_owner_bypasses_all_mapped_permissions_without_stored_grants():
    client, db, _, engine = _environment(AdminRole.OWNER)
    try:
        for path, _ in ROUTE_CASES:
            assert client.get(path).status_code == 200
    finally:
        db.close()
        engine.dispose()


def test_admin_unmapped_legacy_route_fails_closed():
    client, db, _, engine = _environment()
    try:
        response = client.get("/api/v1/unmapped")
        assert response.status_code == 403
        assert "belum dikonfigurasi" in response.json()["detail"]
    finally:
        db.close()
        engine.dispose()


def test_baseline_permissions_cover_every_declared_permission():
    assert set(BASELINE_ADMIN_PERMISSIONS) == {
        permission.value for permission in AdminPermissionName
    }
    assert len(BASELINE_ADMIN_PERMISSIONS) == len(AdminPermissionName)
